CREATE TABLE memory.student_controls (
 student_id uuid PRIMARY KEY REFERENCES identity.users(id) ON DELETE CASCADE,
 epoch bigint NOT NULL DEFAULT 0,updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE memory.memories (
 id uuid PRIMARY KEY,student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 type varchar(16) NOT NULL CHECK(type IN ('GOAL','PREFERENCE','WEAKNESS','PROGRESS')),
 slot varchar(32) NOT NULL,value text,fingerprint char(64) NOT NULL,
 status varchar(16) NOT NULL CHECK(status IN ('ACTIVE','CONFLICT','DELETED','EXPIRED','INACTIVE')),
 revision bigint NOT NULL DEFAULT 1,manual boolean NOT NULL DEFAULT false,manual_at timestamptz,
 confidence double precision NOT NULL,salience double precision NOT NULL DEFAULT 1,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 last_evidence_at timestamptz NOT NULL DEFAULT clock_timestamp(),expires_at timestamptz NOT NULL,
 CHECK(value IS NULL OR octet_length(value)<=360),CHECK(confidence BETWEEN 0 AND 1)
);
CREATE UNIQUE INDEX memory_active_fingerprint ON memory.memories(student_id,type,fingerprint) WHERE status IN ('ACTIVE','CONFLICT');
CREATE INDEX memory_owner_status ON memory.memories(student_id,status,expires_at);
CREATE TABLE memory.sources (
 memory_id uuid NOT NULL REFERENCES memory.memories(id) ON DELETE CASCADE,
 message_id uuid NOT NULL REFERENCES aichat.ai_messages(id) ON DELETE CASCADE,
 session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id) ON DELETE CASCADE,
 job_id uuid NOT NULL REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,
 generation bigint NOT NULL,created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(memory_id,message_id)
);
CREATE TABLE memory.suppressions (
 student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 kind varchar(12) NOT NULL CHECK(kind IN ('SOURCE','FINGERPRINT')),key text NOT NULL,
 reason varchar(24) NOT NULL,created_at timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(student_id,kind,key)
);
CREATE TABLE memory.changes (
 id uuid PRIMARY KEY,memory_id uuid NOT NULL REFERENCES memory.memories(id) ON DELETE CASCADE,
 student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 action varchar(24) NOT NULL,revision bigint NOT NULL,value_hash char(64),created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
ALTER TABLE aichat.ai_jobs ADD COLUMN context_epoch bigint NOT NULL DEFAULT 0;
ALTER TABLE aichat.ai_context_heads ADD COLUMN memory_epoch bigint NOT NULL DEFAULT 0;
CREATE TABLE memory.job_refs (
 job_id uuid NOT NULL REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,attempt integer NOT NULL,fence bigint NOT NULL,
 memory_id uuid NOT NULL REFERENCES memory.memories(id) ON DELETE CASCADE,revision bigint NOT NULL,
 PRIMARY KEY(job_id,attempt,fence,memory_id)
);
ALTER TABLE aichat.ai_context_events DROP CONSTRAINT ai_context_events_kind_check;
ALTER TABLE aichat.ai_context_events ADD CONSTRAINT ai_context_events_kind_check CHECK(kind IN ('COMPRESSED','CORRECTED','FALLBACK','RESET','CLOSED'));
CREATE UNIQUE INDEX context_closed_range ON aichat.ai_context_events(session_id,generation,source_from,source_to) WHERE kind='CLOSED';
ALTER TABLE aichat.ai_extraction_reservations DROP CONSTRAINT ai_extraction_reservations_status_check;
ALTER TABLE aichat.ai_extraction_reservations ADD CONSTRAINT ai_extraction_reservations_status_check CHECK(status IN ('RESERVED','RUNNING','RETRY_WAIT','SUCCEEDED','INVALIDATED','FAILED'));
UPDATE aichat.ai_extraction_reservations SET extractor_version='extractive-v1';
UPDATE aichat.ai_extraction_reservations r SET status='INVALIDATED' WHERE status<>'INVALIDATED' AND EXISTS(SELECT 1 FROM aichat.ai_extraction_reservations x WHERE x.id<r.id AND x.status<>'INVALIDATED' AND (x.session_id,x.generation,x.source_from,x.source_to,x.extractor_version)=(r.session_id,r.generation,r.source_from,r.source_to,r.extractor_version));
CREATE UNIQUE INDEX extraction_range_key ON aichat.ai_extraction_reservations(session_id,generation,source_from,source_to,extractor_version) WHERE status<>'INVALIDATED';
ALTER TABLE aichat.ai_extraction_reservations ALTER COLUMN extractor_version SET DEFAULT 'extractive-v1';
ALTER TABLE aichat.ai_extraction_reservations ADD COLUMN worker_id uuid,ADD COLUMN epoch bigint NOT NULL DEFAULT 0,
 ADD COLUMN attempt integer NOT NULL DEFAULT 0,ADD COLUMN fence bigint NOT NULL DEFAULT 0,
 ADD COLUMN lease_until timestamptz,ADD COLUMN available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 ADD COLUMN deadline_at timestamptz NOT NULL DEFAULT (clock_timestamp()+interval '5 minutes'),
 ADD COLUMN cursor_seq bigint,ADD COLUMN claim_to_seq bigint,ADD COLUMN has_more boolean NOT NULL DEFAULT false,
 ADD COLUMN completed_at timestamptz,ADD COLUMN error_code varchar(32);
CREATE TABLE memory.staging (
 id uuid PRIMARY KEY,reservation_id uuid NOT NULL REFERENCES aichat.ai_extraction_reservations(id) ON DELETE CASCADE,
 student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,fence bigint NOT NULL,
 message_id uuid NOT NULL REFERENCES aichat.ai_messages(id) ON DELETE CASCADE,type varchar(16) NOT NULL,
 value text NOT NULL CHECK(octet_length(value)<=360),fingerprint char(64) NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),UNIQUE(reservation_id,fence,message_id,type,fingerprint)
);
CREATE FUNCTION memory.source_valid(p_memory uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,memory,aichat AS $$
 SELECT EXISTS(SELECT 1 FROM memory.sources x JOIN aichat.ai_sessions s ON s.id=x.session_id JOIN aichat.ai_jobs j ON j.id=x.job_id JOIN aichat.ai_messages m ON m.id=x.message_id WHERE x.memory_id=p_memory AND s.status IN ('OPEN','CLOSED') AND s.generation=x.generation AND j.status='SUCCEEDED' AND j.generation=x.generation AND m.role='USER')
$$;
CREATE FUNCTION aichat.job_memory_valid(p_job uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,memory,aichat AS $$
 SELECT NOT EXISTS(SELECT 1 FROM memory.job_refs r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN memory.memories m ON m.id=r.memory_id WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND (m.status<>'ACTIVE' OR m.value IS NULL OR m.revision<>r.revision OR m.expires_at<=clock_timestamp() OR (NOT m.manual AND NOT memory.source_valid(m.id))))
$$;
CREATE OR REPLACE FUNCTION aichat.checkpoint_scope(p_session uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity,memory AS $$
DECLARE s aichat.ai_sessions%ROWTYPE; h aichat.ai_context_heads%ROWTYPE; u text; active boolean; e bigint;
BEGIN
 SELECT student_id INTO s.student_id FROM aichat.ai_sessions WHERE id=p_session;
 IF NOT FOUND THEN RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001'; END IF;
 SELECT status INTO u FROM identity.users WHERE id=s.student_id FOR UPDATE;
 INSERT INTO memory.student_controls(student_id) VALUES(s.student_id) ON CONFLICT DO NOTHING;
 SELECT epoch INTO e FROM memory.student_controls WHERE student_id=s.student_id FOR UPDATE;
 SELECT * INTO s FROM aichat.ai_sessions WHERE id=p_session FOR UPDATE;
 SELECT * INTO h FROM aichat.ai_context_heads WHERE session_id=p_session;
 SELECT EXISTS(SELECT 1 FROM aichat.ai_jobs WHERE session_id=p_session AND status IN ('QUEUED','RUNNING','RETRY_WAIT')) INTO active;
 RETURN jsonb_build_object('sessionId',s.id,'generation',s.generation,'memoryEpoch',e,'deleted',u<>'ACTIVE' OR s.status IN ('DELETING','DELETED') OR EXISTS(SELECT 1 FROM aichat.ai_tombstones WHERE session_id=p_session),'active',active,'head',CASE WHEN h.memory_epoch=e THEN h.config ELSE NULL END,'expiresAt',extract(epoch FROM h.expires_at),'runningNamespace',(SELECT id::text||'-'||attempt||'-'||fence FROM aichat.ai_jobs WHERE id=s.active_job AND status='RUNNING'));
END $$;
CREATE OR REPLACE FUNCTION aichat.checkpoint_guard(p_job uuid,p_worker uuid,p_generation bigint,p_attempt integer,p_fence bigint) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity,memory AS $$
DECLARE sid uuid;j aichat.ai_jobs%ROWTYPE;scope jsonb;
BEGIN
 SELECT session_id INTO sid FROM aichat.ai_jobs WHERE id=p_job;
 IF sid IS NULL THEN RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001'; END IF;
 scope:=aichat.checkpoint_scope(sid);SELECT * INTO j FROM aichat.ai_jobs WHERE id=p_job FOR UPDATE;
 IF (scope->>'deleted')::boolean OR j.status<>'RUNNING' OR j.worker_id<>p_worker OR j.generation<>p_generation OR j.generation<>(scope->>'generation')::bigint OR j.attempt<>p_attempt OR j.fence<>p_fence OR j.lease_until<=clock_timestamp() OR j.deadline_at<=clock_timestamp() OR j.context_epoch<>(scope->>'memoryEpoch')::bigint OR NOT aichat.job_memory_valid(p_job) OR (scope->>'runningNamespace') IS DISTINCT FROM p_job::text||'-'||p_attempt||'-'||p_fence THEN RAISE EXCEPTION 'MEMORY_CONFLICT' USING ERRCODE='P0001'; END IF;
 INSERT INTO aichat.ai_context_heads(session_id,generation,memory_epoch) VALUES(sid,p_generation,j.context_epoch) ON CONFLICT DO NOTHING;
 RETURN scope||jsonb_build_object('jobSeq',j.seq);
END $$;
REVOKE ALL ON FUNCTION memory.source_valid(uuid),aichat.job_memory_valid(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION memory.source_valid(uuid),aichat.job_memory_valid(uuid) TO tutor_app;
REVOKE ALL ON ALL TABLES IN SCHEMA memory FROM tutor_ai;
ALTER DEFAULT PRIVILEGES IN SCHEMA memory REVOKE SELECT ON TABLES FROM tutor_ai;
