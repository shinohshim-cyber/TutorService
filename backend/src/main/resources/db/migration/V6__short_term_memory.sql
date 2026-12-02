CREATE TABLE aichat.ai_context_heads (
 session_id uuid PRIMARY KEY REFERENCES aichat.ai_sessions(id) ON DELETE CASCADE,
 generation bigint NOT NULL, config jsonb, completed_at timestamptz, expires_at timestamptz
);
CREATE TABLE aichat.ai_checkpoint_candidates (
 job_id uuid PRIMARY KEY REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,
 attempt integer NOT NULL, fence bigint NOT NULL, config jsonb NOT NULL, answer_hash char(64) NOT NULL
);

-- Narrow capabilities: no direct source/job SELECT or UPDATE is granted to tutor_ai.
GRANT USAGE ON SCHEMA aichat TO tutor_ai;
CREATE FUNCTION aichat.checkpoint_scope(p_session uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity AS $$
DECLARE s aichat.ai_sessions%ROWTYPE; h aichat.ai_context_heads%ROWTYPE; u text; active boolean;
BEGIN
 SELECT student_id INTO s.student_id FROM aichat.ai_sessions WHERE id=p_session;
 IF NOT FOUND THEN RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001'; END IF;
 SELECT status INTO u FROM identity.users WHERE id=s.student_id FOR UPDATE;
 SELECT * INTO s FROM aichat.ai_sessions WHERE id=p_session FOR UPDATE;
 SELECT * INTO h FROM aichat.ai_context_heads WHERE session_id=p_session;
 SELECT EXISTS(SELECT 1 FROM aichat.ai_jobs WHERE session_id=p_session AND status IN ('QUEUED','RUNNING','RETRY_WAIT')) INTO active;
 RETURN jsonb_build_object('sessionId',s.id,'generation',s.generation,'deleted',u<>'ACTIVE' OR s.status IN ('DELETING','DELETED') OR EXISTS(SELECT 1 FROM aichat.ai_tombstones WHERE session_id=p_session),'active',active,'head',h.config,'expiresAt',extract(epoch FROM h.expires_at),'runningNamespace',(SELECT id::text||'-'||attempt||'-'||fence FROM aichat.ai_jobs WHERE id=s.active_job AND status='RUNNING'));
END $$;
CREATE FUNCTION aichat.checkpoint_guard(p_job uuid,p_worker uuid,p_generation bigint,p_attempt integer,p_fence bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity AS $$
DECLARE sid uuid; j aichat.ai_jobs%ROWTYPE; scope jsonb;
BEGIN
 SELECT session_id INTO sid FROM aichat.ai_jobs WHERE id=p_job;
 IF sid IS NULL THEN RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001'; END IF;
 scope:=aichat.checkpoint_scope(sid);
 SELECT * INTO j FROM aichat.ai_jobs WHERE id=p_job FOR UPDATE;
 IF (scope->>'deleted')::boolean OR j.status<>'RUNNING' OR j.worker_id<>p_worker OR j.generation<>p_generation OR j.generation<>(scope->>'generation')::bigint OR j.attempt<>p_attempt OR j.fence<>p_fence OR j.lease_until<=clock_timestamp() OR j.deadline_at<=clock_timestamp() OR (scope->>'runningNamespace') IS DISTINCT FROM p_job::text||'-'||p_attempt||'-'||p_fence THEN
  RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001';
 END IF;
 INSERT INTO aichat.ai_context_heads(session_id,generation) VALUES(sid,p_generation) ON CONFLICT DO NOTHING;
 RETURN scope;
END $$;
CREATE FUNCTION aichat.checkpoint_stage(p_job uuid,p_worker uuid,p_generation bigint,p_attempt integer,p_fence bigint,p_config jsonb,p_hash text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity AS $$
BEGIN
 PERFORM aichat.checkpoint_guard(p_job,p_worker,p_generation,p_attempt,p_fence);
 INSERT INTO aichat.ai_checkpoint_candidates(job_id,attempt,fence,config,answer_hash) VALUES(p_job,p_attempt,p_fence,p_config,p_hash)
 ON CONFLICT(job_id) DO UPDATE SET attempt=EXCLUDED.attempt,fence=EXCLUDED.fence,config=EXCLUDED.config,answer_hash=EXCLUDED.answer_hash;
END $$;
CREATE FUNCTION aichat.checkpoint_sessions() RETURNS SETOF uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,aichat AS $$ SELECT session_id FROM aichat.ai_context_heads $$;
REVOKE ALL ON FUNCTION aichat.checkpoint_scope(uuid),aichat.checkpoint_guard(uuid,uuid,bigint,integer,bigint),aichat.checkpoint_stage(uuid,uuid,bigint,integer,bigint,jsonb,text),aichat.checkpoint_sessions() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aichat.checkpoint_scope(uuid),aichat.checkpoint_guard(uuid,uuid,bigint,integer,bigint),aichat.checkpoint_stage(uuid,uuid,bigint,integer,bigint,jsonb,text),aichat.checkpoint_sessions() TO tutor_ai;
