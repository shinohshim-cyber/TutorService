CREATE TABLE aichat.ai_context_events (
 id uuid PRIMARY KEY,session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id) ON DELETE CASCADE,
 job_id uuid REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,generation bigint NOT NULL,
 kind varchar(16) NOT NULL CHECK(kind IN ('COMPRESSED','CORRECTED','FALLBACK','RESET')),
 revision bigint NOT NULL,source_from bigint NOT NULL,source_to bigint NOT NULL,
 summary_hash char(64),lineage_hash char(64),source_refs jsonb NOT NULL DEFAULT '[]',
 estimated_before integer NOT NULL DEFAULT 0,estimated_after integer NOT NULL DEFAULT 0,
 summarizer varchar(32) NOT NULL DEFAULT 'extractive-v1',valid boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),UNIQUE(job_id,kind,summarizer)
);
CREATE TABLE aichat.ai_extraction_reservations (
 id uuid PRIMARY KEY,event_id uuid NOT NULL UNIQUE REFERENCES aichat.ai_context_events(id) ON DELETE CASCADE,
 session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id) ON DELETE CASCADE,generation bigint NOT NULL,
 source_from bigint NOT NULL,source_to bigint NOT NULL,
 extractor_version varchar(32) NOT NULL DEFAULT 'pending-phase8',
 status varchar(16) NOT NULL DEFAULT 'RESERVED' CHECK(status IN ('RESERVED','INVALIDATED')),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE OR REPLACE FUNCTION aichat.checkpoint_guard(p_job uuid,p_worker uuid,p_generation bigint,p_attempt integer,p_fence bigint) RETURNS jsonb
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
 RETURN scope||jsonb_build_object('jobSeq',j.seq);
END $$;
REVOKE ALL ON FUNCTION aichat.checkpoint_guard(uuid,uuid,bigint,integer,bigint) FROM PUBLIC;
