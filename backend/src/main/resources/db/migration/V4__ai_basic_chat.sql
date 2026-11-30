CREATE TABLE aichat.ai_sessions (
 id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES identity.users(id), thread_id uuid NOT NULL UNIQUE,
 title varchar(80) NOT NULL, status varchar(12) NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','CLOSED')),
 next_seq bigint NOT NULL DEFAULT 1, fence bigint NOT NULL DEFAULT 0, active_turn uuid, lease_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), CHECK(next_seq>0 AND fence>=0)
);
CREATE INDEX ai_session_owner ON aichat.ai_sessions(student_id,id);
CREATE TABLE aichat.ai_turns (
 id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id), client_message_id uuid NOT NULL,
 request_hash char(64) NOT NULL, status varchar(12) NOT NULL CHECK(status IN ('RUNNING','SUCCEEDED','FAILED')),
 fence bigint NOT NULL, error_code varchar(40), created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(session_id,client_message_id), UNIQUE(session_id,id)
);
ALTER TABLE aichat.ai_sessions ADD FOREIGN KEY(id,active_turn) REFERENCES aichat.ai_turns(session_id,id);
CREATE TABLE aichat.ai_messages (
 id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id), turn_id uuid NOT NULL,
 message_seq bigint NOT NULL CHECK(message_seq>0), role varchar(12) NOT NULL CHECK(role IN ('USER','ASSISTANT')),
 body text NOT NULL CHECK(octet_length(body)<=8000 AND length(trim(body))>0), created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(session_id,turn_id) REFERENCES aichat.ai_turns(session_id,id), UNIQUE(session_id,message_seq), UNIQUE(turn_id,role)
);
CREATE TABLE aichat.ai_outbox_events (
 id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES aichat.ai_sessions(id), turn_id uuid NOT NULL REFERENCES aichat.ai_turns(id),
 type varchar(30) NOT NULL CHECK(type IN ('AI_TURN_REQUESTED','AI_TURN_SUCCEEDED','AI_TURN_FAILED')),
 fence bigint NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(turn_id,type,fence)
);
