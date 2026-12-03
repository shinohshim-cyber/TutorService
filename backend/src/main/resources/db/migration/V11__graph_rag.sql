CREATE TABLE rag.graph_concepts(id varchar(40) PRIMARY KEY,label varchar(60) NOT NULL,aliases jsonb NOT NULL,catalog varchar(40) NOT NULL DEFAULT 'foundation-math-v1');
INSERT INTO rag.graph_concepts(id,label,aliases) VALUES
 ('fraction','분수','["분수"]'),('numerator','분자','["분자"]'),('denominator','분모','["분모"]'),
 ('common-denominator','통분','["통분","공통 분모","분모 맞추기"]'),('fraction-addition','분수 덧셈','["분수 덧셈","분수의 덧셈","분수 더하기"]'),
 ('simplification','약분','["약분","기약분수"]'),('multiplication','곱셈','["곱셈","구구단"]'),('division','나눗셈','["나눗셈","나누기"]'),
 ('equation','방정식','["방정식"]'),('function','함수','["함수"]'),('probability','확률','["확률"]'),('graph','그래프','["그래프"]');
CREATE TABLE rag.graph_prerequisites(before_id varchar(40) REFERENCES rag.graph_concepts(id),after_id varchar(40) REFERENCES rag.graph_concepts(id),PRIMARY KEY(before_id,after_id),CHECK(before_id<>after_id));
INSERT INTO rag.graph_prerequisites VALUES ('numerator','fraction'),('denominator','fraction'),('fraction','common-denominator'),('common-denominator','fraction-addition'),('multiplication','division'),('division','simplification'),('fraction','simplification'),('equation','function'),('function','graph');
CREATE TABLE rag.graph_observations(
 id uuid PRIMARY KEY,memory_id uuid NOT NULL REFERENCES memory.memories(id) ON DELETE CASCADE,
 student_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE CASCADE,concept_id varchar(40) NOT NULL REFERENCES rag.graph_concepts(id),
 source_revision bigint NOT NULL,confidence double precision NOT NULL CHECK(confidence BETWEEN 0 AND 1),expires_at timestamptz NOT NULL,
 active boolean NOT NULL DEFAULT true,UNIQUE(memory_id,concept_id)
);
CREATE TABLE rag.graph_scopes(
 scope_key varchar(100) PRIMARY KEY,kind varchar(16) NOT NULL CHECK(kind IN ('CATALOG','DOCUMENT','STUDENT')),entity_id uuid,
 desired_version bigint NOT NULL DEFAULT 1,source_token uuid NOT NULL DEFAULT gen_random_uuid(),dirty boolean NOT NULL DEFAULT true,
 posted_version bigint NOT NULL DEFAULT 0,lease_token uuid,lease_until timestamptz,available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 attempt integer NOT NULL DEFAULT 0,last_error varchar(32),updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),posted_at timestamptz
);
CREATE TABLE rag.graph_state(id integer PRIMARY KEY CHECK(id=1),store_id uuid,audit_cursor varchar(100),updated_at timestamptz NOT NULL DEFAULT clock_timestamp());
INSERT INTO rag.graph_state(id) VALUES(1);
CREATE TABLE rag.job_graph_contexts(job_id uuid NOT NULL REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,attempt integer NOT NULL,fence bigint NOT NULL,
 mode varchar(24) NOT NULL,reason varchar(32) NOT NULL,context jsonb NOT NULL,presented jsonb NOT NULL DEFAULT '[]',PRIMARY KEY(job_id,attempt,fence));
CREATE TABLE rag.job_graph_observations(job_id uuid NOT NULL REFERENCES aichat.ai_jobs(id) ON DELETE CASCADE,attempt integer NOT NULL,fence bigint NOT NULL,
 observation_id uuid NOT NULL,source_revision bigint NOT NULL,PRIMARY KEY(job_id,attempt,fence,observation_id));
CREATE FUNCTION rag.graph_mark(p_kind text,p_id uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rag AS $$
BEGIN
 INSERT INTO rag.graph_scopes(scope_key,kind,entity_id) VALUES(p_kind||':'||coalesce(p_id::text,'foundation-math-v1'),p_kind,p_id)
 ON CONFLICT(scope_key) DO UPDATE SET desired_version=rag.graph_scopes.desired_version+1,source_token=gen_random_uuid(),dirty=true,attempt=0,last_error=NULL,available_at=clock_timestamp(),updated_at=clock_timestamp();
END $$;
CREATE FUNCTION rag.graph_dirty() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,rag,memory,identity AS $$
DECLARE uid uuid;mid uuid;
BEGIN
 IF TG_TABLE_SCHEMA='rag' AND TG_TABLE_NAME='documents' THEN
  IF TG_OP<>'UPDATE' THEN PERFORM rag.graph_mark('DOCUMENT',coalesce(NEW.id,OLD.id));
  ELSIF (NEW.status,NEW.revision,NEW.owner_id,NEW.profile) IS DISTINCT FROM (OLD.status,OLD.revision,OLD.owner_id,OLD.profile) THEN PERFORM rag.graph_mark('DOCUMENT',NEW.id);END IF;
 ELSIF TG_TABLE_SCHEMA='rag' AND TG_TABLE_NAME='chunks' THEN
  IF TG_OP<>'UPDATE' THEN PERFORM rag.graph_mark('DOCUMENT',coalesce(NEW.document_id,OLD.document_id));
  ELSIF (NEW.body,NEW.revision,NEW.document_id,NEW.profile,NEW.page,NEW.heading) IS DISTINCT FROM (OLD.body,OLD.revision,OLD.document_id,OLD.profile,OLD.page,OLD.heading) THEN PERFORM rag.graph_mark('DOCUMENT',NEW.document_id);END IF;
 ELSIF TG_TABLE_NAME='memories' THEN
  IF coalesce(NEW.type,OLD.type)='WEAKNESS' THEN PERFORM rag.graph_mark('STUDENT',coalesce(NEW.student_id,OLD.student_id));END IF;
 ELSIF TG_TABLE_NAME='sources' THEN
  SELECT student_id INTO uid FROM memory.memories WHERE id=coalesce(NEW.memory_id,OLD.memory_id) AND type='WEAKNESS';
  IF uid IS NOT NULL THEN PERFORM rag.graph_mark('STUDENT',uid);END IF;
 ELSIF TG_TABLE_SCHEMA='identity' THEN
  IF coalesce(NEW.role,OLD.role)='STUDENT' THEN
   uid:=coalesce(NEW.id,OLD.id);PERFORM rag.graph_mark('STUDENT',uid);
   IF TG_OP='DELETE' OR (TG_OP='UPDATE' AND NEW.status<>OLD.status) THEN
    FOR mid IN SELECT id FROM rag.documents WHERE owner_id=uid ORDER BY id LOOP PERFORM rag.graph_mark('DOCUMENT',mid);END LOOP;
   END IF;
  END IF;
 END IF;
 RETURN coalesce(NEW,OLD);
END $$;
CREATE TRIGGER graph_document_dirty AFTER INSERT OR UPDATE OR DELETE ON rag.documents FOR EACH ROW EXECUTE FUNCTION rag.graph_dirty();
CREATE TRIGGER graph_chunk_dirty AFTER INSERT OR UPDATE OR DELETE ON rag.chunks FOR EACH ROW EXECUTE FUNCTION rag.graph_dirty();
CREATE TRIGGER graph_memory_dirty AFTER INSERT OR UPDATE OR DELETE ON memory.memories FOR EACH ROW EXECUTE FUNCTION rag.graph_dirty();
CREATE TRIGGER graph_source_dirty AFTER INSERT OR UPDATE OR DELETE ON memory.sources FOR EACH ROW EXECUTE FUNCTION rag.graph_dirty();
CREATE TRIGGER graph_account_dirty AFTER INSERT OR UPDATE OF status OR DELETE ON identity.users FOR EACH ROW EXECUTE FUNCTION rag.graph_dirty();
SELECT rag.graph_mark('CATALOG',NULL);
SELECT rag.graph_mark('DOCUMENT',id) FROM rag.documents;
SELECT rag.graph_mark('STUDENT',id) FROM identity.users WHERE role='STUDENT';
CREATE FUNCTION rag.observation_valid(p_observation uuid,p_user uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,rag,memory,identity AS $$
 SELECT EXISTS(SELECT 1 FROM rag.graph_observations o JOIN memory.memories m ON m.id=o.memory_id JOIN identity.users u ON u.id=o.student_id
 WHERE o.id=p_observation AND o.student_id=p_user AND m.student_id=p_user AND u.status='ACTIVE' AND u.role='STUDENT' AND o.active AND o.expires_at>clock_timestamp()
 AND m.status='ACTIVE' AND m.type='WEAKNESS' AND m.value IS NOT NULL AND m.revision=o.source_revision AND m.expires_at>clock_timestamp() AND (m.manual OR memory.source_valid(m.id)))
$$;
CREATE OR REPLACE FUNCTION aichat.job_memory_valid(p_job uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,memory,aichat,rag AS $$
 SELECT NOT EXISTS(SELECT 1 FROM memory.job_refs r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN memory.memories m ON m.id=r.memory_id WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND (m.status<>'ACTIVE' OR m.value IS NULL OR m.revision<>r.revision OR m.expires_at<=clock_timestamp() OR (NOT m.manual AND NOT memory.source_valid(m.id))))
 AND NOT EXISTS(SELECT 1 FROM rag.job_refs r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN aichat.ai_sessions s ON s.id=j.session_id LEFT JOIN rag.documents d ON d.id=r.document_id LEFT JOIN rag.chunks c ON c.id=r.chunk_id WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND (d.id IS NULL OR c.id IS NULL OR d.status<>'READY' OR d.revision<>r.revision OR c.revision<>r.revision OR c.profile<>d.profile OR NOT rag.accessible(d.id,s.student_id)))
 AND NOT EXISTS(SELECT 1 FROM rag.job_graph_observations r JOIN aichat.ai_jobs j ON j.id=r.job_id JOIN aichat.ai_sessions s ON s.id=j.session_id LEFT JOIN rag.graph_observations o ON o.id=r.observation_id WHERE r.job_id=p_job AND r.attempt=j.attempt AND r.fence=j.fence AND (o.id IS NULL OR o.source_revision<>r.source_revision OR NOT rag.observation_valid(r.observation_id,s.student_id)))
$$;
REVOKE ALL ON FUNCTION rag.graph_mark(text,uuid),rag.graph_dirty(),rag.observation_valid(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION rag.graph_mark(text,uuid),rag.observation_valid(uuid,uuid) TO tutor_app;
REVOKE ALL ON ALL TABLES IN SCHEMA rag FROM tutor_ai;
