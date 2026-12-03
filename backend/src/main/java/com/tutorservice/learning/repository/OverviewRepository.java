package com.tutorservice.learning.repository;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
@Repository
public class OverviewRepository {
 private final JdbcTemplate db;
 public OverviewRepository(JdbcTemplate db){this.db=db;}
 public Map<String,Object> sessions(UUID user){return db.queryForMap("SELECT count(*) AS total,count(*) FILTER(WHERE status='OPEN') AS open,count(*) FILTER(WHERE status='CLOSED') AS closed FROM aichat.ai_sessions WHERE student_id=? AND status IN ('OPEN','CLOSED')",user);}
 public List<Map<String,Object>> jobs(UUID user){return db.queryForList("SELECT j.status,count(*) AS count FROM aichat.ai_jobs j JOIN aichat.ai_sessions s ON s.id=j.session_id WHERE s.student_id=? AND s.status IN ('OPEN','CLOSED') GROUP BY j.status ORDER BY j.status",user);}
 public List<Map<String,Object>> activity(UUID user){return db.queryForList("WITH days AS (SELECT generate_series((clock_timestamp() AT TIME ZONE 'Asia/Seoul')::date-6,(clock_timestamp() AT TIME ZONE 'Asia/Seoul')::date,interval '1 day')::date AS day), own AS (SELECT (j.created_at AT TIME ZONE 'Asia/Seoul')::date AS day,j.status FROM aichat.ai_jobs j JOIN aichat.ai_sessions s ON s.id=j.session_id WHERE s.student_id=? AND s.status IN ('OPEN','CLOSED') AND j.created_at>=(((clock_timestamp() AT TIME ZONE 'Asia/Seoul')::date-6)::timestamp AT TIME ZONE 'Asia/Seoul')) SELECT days.day::text AS date,count(own.day) AS questions,count(own.day) FILTER(WHERE own.status='SUCCEEDED') AS completed FROM days LEFT JOIN own ON own.day=days.day GROUP BY days.day ORDER BY days.day",user);}
 public List<Map<String,Object>> memories(UUID user){return db.queryForList("SELECT type,status,count(*) AS count FROM memory.memories WHERE student_id=? AND status IN ('ACTIVE','CONFLICT') AND value IS NOT NULL AND expires_at>clock_timestamp() AND (manual OR memory.source_valid(id)) GROUP BY type,status ORDER BY type,status",user);}
 public List<Map<String,Object>> documents(UUID user){return db.queryForList("SELECT (d.owner_id=?) AS owned,d.status,count(*) AS count FROM rag.documents d WHERE d.status<>'DELETED' AND rag.accessible(d.id,?) GROUP BY 1,2 ORDER BY owned,d.status",user,user);}
 public boolean observationPending(UUID user){return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM rag.graph_scopes WHERE scope_key='STUDENT:'||?::text AND dirty)",Boolean.class,user));}
 public String now(){return db.queryForObject("SELECT clock_timestamp()",java.sql.Timestamp.class).toInstant().toString();}
}
