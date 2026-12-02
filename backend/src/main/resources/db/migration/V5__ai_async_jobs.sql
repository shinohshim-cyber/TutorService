ALTER TABLE aichat.ai_sessions DROP CONSTRAINT ai_sessions_status_check;
ALTER TABLE aichat.ai_sessions ADD CONSTRAINT ai_sessions_status_check CHECK(status IN ('OPEN','CLOSED','DELETING','DELETED'));
ALTER TABLE aichat.ai_sessions ADD COLUMN generation bigint NOT NULL DEFAULT 1 CHECK(generation>0), ADD COLUMN next_job_seq bigint NOT NULL DEFAULT 1, ADD COLUMN active_job uuid;
ALTER TABLE aichat.ai_turns DROP CONSTRAINT ai_turns_status_check;
ALTER TABLE aichat.ai_turns ADD CONSTRAINT ai_turns_status_check CHECK(status IN ('QUEUED','RUNNING','RETRY_WAIT','SUCCEEDED','FAILED','CANCELLED'));
CREATE TABLE aichat.ai_jobs (
 id uuid PRIMARY KEY REFERENCES aichat.ai_turns(id), session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id),
 seq bigint NOT NULL, generation bigint NOT NULL, status varchar(12) NOT NULL CHECK(status IN ('QUEUED','RUNNING','RETRY_WAIT','SUCCEEDED','FAILED','CANCELLED')),
 attempt integer NOT NULL DEFAULT 0, fence bigint NOT NULL DEFAULT 0, worker_id uuid, lease_until timestamptz,
 available_at timestamptz NOT NULL DEFAULT now(), deadline_at timestamptz NOT NULL DEFAULT (now()+interval '5 minutes'),
 answer_id uuid REFERENCES aichat.ai_messages(id) ON DELETE SET NULL, result_hash char(64), error_code varchar(40), preview_seq bigint NOT NULL DEFAULT 0,
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(session_id,seq), CHECK(attempt>=0 AND fence>=0)
);
CREATE INDEX ai_job_recovery ON aichat.ai_jobs(status,available_at,lease_until);
ALTER TABLE aichat.ai_sessions ADD FOREIGN KEY(active_job) REFERENCES aichat.ai_jobs(id);
ALTER TABLE aichat.ai_outbox_events ADD COLUMN status varchar(12) NOT NULL DEFAULT 'DELIVERED', ADD COLUMN lease_token uuid, ADD COLUMN lease_until timestamptz, ADD COLUMN published_at timestamptz, ADD COLUMN attempts integer NOT NULL DEFAULT 0;
ALTER TABLE aichat.ai_outbox_events ALTER COLUMN status SET DEFAULT 'PENDING';
ALTER TABLE aichat.ai_outbox_events DROP CONSTRAINT ai_outbox_events_type_check;
ALTER TABLE aichat.ai_outbox_events ADD CONSTRAINT ai_outbox_events_type_check CHECK(type IN ('AI_TURN_REQUESTED','AI_TURN_SUCCEEDED','AI_TURN_FAILED','AI_TURN_CANCELLED'));
ALTER TABLE aichat.ai_outbox_events ADD CONSTRAINT ai_outbox_status_check CHECK(status IN ('PENDING','LEASED','SENT','DELIVERED'));
CREATE INDEX ai_outbox_pending ON aichat.ai_outbox_events(status,created_at) WHERE status<>'DELIVERED';
CREATE TABLE aichat.ai_tombstones(session_id uuid PRIMARY KEY REFERENCES aichat.ai_sessions(id), generation bigint NOT NULL, deleted_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE aichat.ai_cleanup(session_id uuid PRIMARY KEY REFERENCES aichat.ai_sessions(id), status varchar(12) NOT NULL DEFAULT 'PENDING', completed_at timestamptz);
CREATE TABLE aichat.ai_dead_letters(job_id uuid PRIMARY KEY REFERENCES aichat.ai_jobs(id), error_code varchar(40) NOT NULL, published_at timestamptz, created_at timestamptz NOT NULL DEFAULT now());
