CREATE TABLE rag.documents (
 id uuid PRIMARY KEY,owner_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 client_id uuid NOT NULL,filename varchar(100) NOT NULL,media_type varchar(32) NOT NULL,
 checksum char(64) NOT NULL,raw bytea,revision bigint NOT NULL DEFAULT 1,
 status varchar(16) NOT NULL CHECK(status IN ('UPLOADED','PROCESSING','READY','FAILED','DELETED')),
 profile varchar(100) NOT NULL DEFAULT 'bge-m3-79076464-1024-byte500-80-v1',
 fence bigint NOT NULL DEFAULT 0,attempt integer NOT NULL DEFAULT 0,lease_until timestamptz,
 available_at timestamptz NOT NULL DEFAULT clock_timestamp(),deadline_at timestamptz NOT NULL DEFAULT clock_timestamp()+interval '10 minutes',
 error_code varchar(32),created_at timestamptz NOT NULL DEFAULT clock_timestamp(),updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(owner_id,client_id),CHECK(raw IS NULL OR octet_length(raw)<=131072)
);
CREATE TABLE rag.grants (
 document_id uuid NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
 student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,
 active boolean NOT NULL DEFAULT true,created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(document_id,student_id)
);
CREATE TABLE rag.chunks (
 id uuid PRIMARY KEY,document_id uuid NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
 revision bigint NOT NULL,ordinal integer NOT NULL,page integer NOT NULL,heading varchar(80) NOT NULL,
 start_offset integer NOT NULL,end_offset integer NOT NULL,body text NOT NULL CHECK(octet_length(body)<=500),
 checksum char(64) NOT NULL,embedding vector(1024),profile varchar(100) NOT NULL,
 UNIQUE(document_id,revision,ordinal)
);
CREATE INDEX rag_chunk_document ON rag.chunks(document_id,revision);
CREATE INDEX rag_document_owner ON rag.documents(owner_id,status);
CREATE TABLE rag.job_refs (
 job_id uuid NOT NULL REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,attempt integer NOT NULL,fence bigint NOT NULL,
 position integer NOT NULL,chunk_id uuid NOT NULL,document_id uuid NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
 revision bigint NOT NULL,presented boolean NOT NULL DEFAULT false,
 PRIMARY KEY(job_id,attempt,fence,position)
);
CREATE FUNCTION rag.accessible(p_doc uuid,p_user uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,rag,identity AS $$
 SELECT EXISTS(SELECT 1 FROM rag.documents d JOIN identity.users o ON o.id=d.owner_id JOIN identity.users u ON u.id=p_user
 WHERE d.id=p_doc AND d.status<>'DELETED' AND o.status='ACTIVE' AND u.status='ACTIVE' AND u.role='STUDENT'
 AND (d.owner_id=p_user OR EXISTS(SELECT 1 FROM rag.grants g WHERE g.document_id=d.id AND g.student_id=p_user AND g.active)))
$$;
CREATE OR REPLACE FUNCTION aichat.job_memory_valid(p_job uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,memory,aichat,rag AS $$
 SELECT NOT EXISTS(SELECT 1 FROM memory.job_refs r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN memory.memories m ON m.id=r.memory_id
 WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND (m.status<>'ACTIVE' OR m.value IS NULL OR m.revision<>r.revision OR m.expires_at<=clock_timestamp() OR (NOT m.manual AND NOT memory.source_valid(m.id))))
 AND NOT EXISTS(SELECT 1 FROM rag.job_refs r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN aichat.ai_sessions s ON s.id=j.session_id
 LEFT JOIN rag.documents d ON d.id=r.document_id LEFT JOIN rag.chunks c ON c.id=r.chunk_id
 WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND
 (d.id IS NULL OR c.id IS NULL OR d.status<>'READY' OR d.revision<>r.revision OR c.revision<>r.revision OR c.profile<>d.profile OR NOT rag.accessible(d.id,s.student_id)))
$$;
REVOKE ALL ON FUNCTION rag.accessible(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rag.accessible(uuid,uuid) TO tutor_app;
REVOKE ALL ON ALL TABLES IN SCHEMA rag FROM tutor_ai;
ALTER DEFAULT PRIVILEGES IN SCHEMA rag REVOKE SELECT ON TABLES FROM tutor_ai;
