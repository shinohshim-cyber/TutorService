-- Separate from raw-message cleanup: Redis can be unavailable after DB deletion.
CREATE TABLE aichat.ai_checkpoint_cleanup (
 session_id uuid PRIMARY KEY REFERENCES aichat.ai_sessions(id) ON DELETE CASCADE,
 generation bigint NOT NULL,status varchar(12) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','DONE')),
 completed_at timestamptz
);
CREATE FUNCTION aichat.checkpoint_swept(p_session uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,aichat,identity AS $$
DECLARE scope jsonb;
BEGIN
 scope:=aichat.checkpoint_scope(p_session);
 IF (scope->>'deleted')::boolean THEN
  INSERT INTO aichat.ai_checkpoint_cleanup(session_id,generation,status,completed_at)
  VALUES(p_session,(scope->>'generation')::bigint,'DONE',clock_timestamp())
  ON CONFLICT(session_id) DO UPDATE SET generation=EXCLUDED.generation,status='DONE',completed_at=EXCLUDED.completed_at;
 END IF;
END $$;
REVOKE ALL ON FUNCTION aichat.checkpoint_swept(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION aichat.checkpoint_swept(uuid) TO tutor_ai;
