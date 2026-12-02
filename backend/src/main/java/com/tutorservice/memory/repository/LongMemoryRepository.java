package com.tutorservice.memory.repository;

import com.tutorservice.common.web.ApiException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class LongMemoryRepository {
    private final JdbcTemplate db;
    public LongMemoryRepository(JdbcTemplate db){this.db=db;}
    public Instant now(){return db.queryForObject("SELECT clock_timestamp()",Timestamp.class).toInstant();}
    public long control(UUID user){
        db.update("INSERT INTO memory.student_controls(student_id) VALUES (?) ON CONFLICT DO NOTHING",user);
        return db.queryForObject("SELECT epoch FROM memory.student_controls WHERE student_id=? FOR UPDATE",Long.class,user);
    }
    public boolean lockUser(UUID user){return db.queryForList("SELECT status,role FROM identity.users WHERE id=? FOR UPDATE",user).stream().anyMatch(r->r.get("status").equals("ACTIVE")&&r.get("role").equals("STUDENT"));}
    public Map<String,Object> session(UUID id){return one("SELECT * FROM aichat.ai_sessions WHERE id=? FOR UPDATE",id);}
    public UUID owner(UUID session){return db.queryForObject("SELECT student_id FROM aichat.ai_sessions WHERE id=?",UUID.class,session);}
    public Map<String,Object> memory(UUID user,UUID id){return one("SELECT * FROM memory.memories WHERE student_id=? AND id=? FOR UPDATE",user,id);}
    private Map<String,Object> one(String sql,Object...args){return db.queryForList(sql,args).stream().findFirst().orElseThrow(ApiException::missing);}
    public List<Map<String,Object>> list(UUID user,UUID cursor,int limit){return db.queryForList("SELECT m.*,(SELECT count(*) FROM memory.sources s WHERE s.memory_id=m.id) AS source_count FROM memory.memories m WHERE student_id=? AND status IN ('ACTIVE','CONFLICT') AND value IS NOT NULL AND expires_at>clock_timestamp() AND (manual OR memory.source_valid(id)) AND (?::uuid IS NULL OR id<?::uuid) ORDER BY id DESC LIMIT ?",user,cursor,cursor,limit+1);}
    public List<Map<String,Object>> active(UUID user){return db.queryForList("SELECT * FROM memory.memories WHERE student_id=? AND status='ACTIVE' AND value IS NOT NULL AND expires_at>clock_timestamp() AND (manual OR memory.source_valid(id)) LIMIT 200",user);}
    public List<Map<String,Object>> sources(UUID memory){return db.queryForList("SELECT session_id,job_id,message_id,generation,created_at FROM memory.sources WHERE memory_id=? ORDER BY created_at,message_id",memory);}
    public void suppress(UUID user,String kind,String key,String reason){db.update("INSERT INTO memory.suppressions(student_id,kind,key,reason) VALUES (?,?,?,?) ON CONFLICT DO NOTHING",user,kind,key,reason);}
    public boolean suppressed(UUID user,UUID source,String fingerprint){return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM memory.suppressions WHERE student_id=? AND ((kind='SOURCE' AND key=?) OR (kind='FINGERPRINT' AND key=?)))",Boolean.class,user,source.toString(),fingerprint));}
    public List<Map<String,Object>> slot(UUID user,String type,String slot){return db.queryForList("SELECT * FROM memory.memories WHERE student_id=? AND type=? AND slot=? AND status IN ('ACTIVE','CONFLICT') AND value IS NOT NULL AND expires_at>clock_timestamp() FOR UPDATE",user,type,slot);}
    public void add(UUID id,UUID user,String type,String slot,String value,String fingerprint,String status,double confidence,int days,Timestamp evidence){db.update("INSERT INTO memory.memories(id,student_id,type,slot,value,fingerprint,status,confidence,last_evidence_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?::timestamptz+(?*interval '1 day'))",id,user,type,slot,value,fingerprint,status,confidence,evidence,evidence,days);audit(user,id,"EXTRACTED",1,fingerprint);}
    public boolean addSource(UUID memory,Map<String,Object> source){return db.update("INSERT INTO memory.sources(memory_id,message_id,session_id,job_id,generation,created_at) VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",memory,source.get("id"),source.get("session_id"),source.get("job_id"),source.get("generation"),source.get("source_at"))==1;}
    public void evidence(UUID memory,int days,Timestamp evidence){db.update("UPDATE memory.memories SET last_evidence_at=greatest(last_evidence_at,?),expires_at=greatest(expires_at,?::timestamptz+(?*interval '1 day')) WHERE id=?",evidence,evidence,days,memory);}
    public void conflict(UUID user,UUID id){db.update("UPDATE memory.memories SET status='CONFLICT',revision=revision+1,updated_at=clock_timestamp() WHERE id=? AND status='ACTIVE'",id);var m=memory(user,id);audit(user,id,"CONFLICT",((Number)m.get("revision")).longValue(),(String)m.get("fingerprint"));}
    public void audit(UUID user,UUID id,String action,long revision,String hash){db.update("INSERT INTO memory.changes(id,memory_id,student_id,action,revision,value_hash) VALUES (?,?,?,?,?,?)",UUID.randomUUID(),id,user,action,revision,hash);}
    public void manual(UUID user,UUID id,String value,String hash,String slot,int days){db.update("UPDATE memory.memories SET value=?,fingerprint=?,slot=?,status='ACTIVE',manual=true,manual_at=clock_timestamp(),revision=revision+1,updated_at=clock_timestamp(),last_evidence_at=clock_timestamp(),expires_at=clock_timestamp()+(?*interval '1 day') WHERE id=?",value,hash,slot,days,id);db.update("DELETE FROM memory.sources WHERE memory_id=?",id);}
    public void remove(UUID id,String status){db.update("UPDATE memory.memories SET status=?,value=NULL,revision=revision+1,updated_at=clock_timestamp() WHERE id=?",status,id);db.update("DELETE FROM memory.sources WHERE memory_id=?",id);}
    public long bump(UUID user,UUID except){
        long epoch=db.queryForObject("UPDATE memory.student_controls SET epoch=epoch+1,updated_at=clock_timestamp() WHERE student_id=? RETURNING epoch",Long.class,user);
        db.update("UPDATE aichat.ai_extraction_reservations r SET status='RETRY_WAIT',lease_until=NULL,available_at=clock_timestamp()+interval '1 second',error_code='MEMORY_CHANGED' FROM aichat.ai_sessions s WHERE r.session_id=s.id AND s.student_id=? AND r.status='RUNNING' AND (?::uuid IS NULL OR r.id<>?::uuid)",user,except,except);
        db.update("DELETE FROM memory.staging WHERE student_id=? AND (?::uuid IS NULL OR reservation_id<>?::uuid)",user,except,except);
        return epoch;
    }
    public void refs(UUID job,int attempt,long fence,List<Map<String,Object>> memories){
        db.update("DELETE FROM memory.job_refs WHERE job_id=? AND attempt=? AND fence=?",job,attempt,fence);
        for(var m:memories)db.update("INSERT INTO memory.job_refs(job_id,attempt,fence,memory_id,revision) VALUES (?,?,?,?,?)",job,attempt,fence,m.get("id"),m.get("revision"));
    }
    public boolean epochValid(UUID job){return Boolean.TRUE.equals(db.queryForObject("SELECT j.context_epoch=c.epoch AND aichat.job_memory_valid(j.id) FROM aichat.ai_jobs j JOIN aichat.ai_sessions s ON s.id=j.session_id JOIN memory.student_controls c ON c.student_id=s.student_id WHERE j.id=?",Boolean.class,job));}
    public int pruneSession(UUID session){return db.update("DELETE FROM memory.sources WHERE session_id=?",session);}
    public List<Map<String,Object>> owned(UUID user){return db.queryForList("SELECT * FROM memory.memories WHERE student_id=? AND status IN ('ACTIVE','CONFLICT') FOR UPDATE",user);}
    public boolean hasSource(UUID id){return Boolean.TRUE.equals(db.queryForObject("SELECT memory.source_valid(?)",Boolean.class,id));}
    public Instant evidenceTime(UUID id){return db.queryForObject("SELECT max(created_at) FROM memory.sources WHERE memory_id=?",Timestamp.class,id)==null?null:db.queryForObject("SELECT max(created_at) FROM memory.sources WHERE memory_id=?",Timestamp.class,id).toInstant();}
    public void shorten(UUID id,Instant evidence,int days){db.update("UPDATE memory.memories SET last_evidence_at=?,expires_at=least(expires_at,?::timestamptz+(?*interval '1 day')) WHERE id=?",Timestamp.from(evidence),Timestamp.from(evidence),days,id);}
    public List<UUID> cleanupUsers(){return db.queryForList("SELECT DISTINCT m.student_id FROM memory.memories m JOIN identity.users u ON u.id=m.student_id WHERE m.status IN ('ACTIVE','CONFLICT') AND (u.status<>'ACTIVE' OR m.expires_at<=clock_timestamp() OR (NOT m.manual AND NOT memory.source_valid(m.id))) LIMIT 20",UUID.class);}
    public void purgeUser(UUID user){db.update("UPDATE memory.memories SET value=NULL,status='DELETED',revision=revision+1 WHERE student_id=? AND status IN ('ACTIVE','CONFLICT')",user);db.update("DELETE FROM memory.staging WHERE student_id=?",user);db.update("DELETE FROM memory.sources s USING memory.memories m WHERE s.memory_id=m.id AND m.student_id=?",user);}
    public void scheduleClosed(UUID session){
        UUID event=UUID.randomUUID();
        int made=db.update("INSERT INTO aichat.ai_context_events(id,session_id,generation,kind,revision,source_from,source_to) SELECT ?,s.id,s.generation,'CLOSED',max(j.seq),1,max(j.seq) FROM aichat.ai_sessions s JOIN aichat.ai_jobs j ON j.session_id=s.id AND j.generation=s.generation AND j.status='SUCCEEDED' WHERE s.id=? AND s.status='CLOSED' AND NOT EXISTS(SELECT 1 FROM aichat.ai_jobs x WHERE x.session_id=s.id AND x.status IN ('QUEUED','RUNNING','RETRY_WAIT')) GROUP BY s.id ON CONFLICT DO NOTHING",event,session);
        if(made==1)db.update("INSERT INTO aichat.ai_extraction_reservations(id,event_id,session_id,generation,source_from,source_to) SELECT ?,id,session_id,generation,source_from,source_to FROM aichat.ai_context_events WHERE id=? ON CONFLICT DO NOTHING",UUID.randomUUID(),event);
    }
    public List<UUID> claimable(){return db.queryForList("SELECT r.id FROM aichat.ai_extraction_reservations r JOIN aichat.ai_context_events e ON e.id=r.event_id WHERE e.valid AND r.status IN ('RESERVED','RETRY_WAIT') AND r.available_at<=clock_timestamp() ORDER BY r.created_at,r.id LIMIT 20",UUID.class);}
    public Map<String,Object> reservation(UUID id,boolean lock){return one("SELECT r.*,s.student_id FROM aichat.ai_extraction_reservations r JOIN aichat.ai_sessions s ON s.id=r.session_id WHERE r.id=?"+(lock?" FOR UPDATE OF r":""),id);}
    public boolean validEvent(UUID id){return Boolean.TRUE.equals(db.queryForObject("SELECT e.valid FROM aichat.ai_extraction_reservations r JOIN aichat.ai_context_events e ON e.id=r.event_id WHERE r.id=?",Boolean.class,id));}
    public List<Map<String,Object>> sourceBatch(Map<String,Object> r){long after=r.get("cursor_seq")==null?((Number)r.get("source_from")).longValue()-1:((Number)r.get("cursor_seq")).longValue();return db.queryForList("SELECT m.id,m.body,m.session_id,m.created_at AS source_at,m.turn_id AS job_id,j.seq,j.generation FROM aichat.ai_messages m JOIN aichat.ai_jobs j ON j.id=m.turn_id WHERE m.session_id=? AND j.generation=? AND j.status='SUCCEEDED' AND m.role='USER' AND j.seq>? AND j.seq<=? ORDER BY j.seq LIMIT 4",r.get("session_id"),r.get("generation"),after,r.get("source_to"));}
    public boolean more(Map<String,Object> r,long seq){return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM aichat.ai_jobs WHERE session_id=? AND generation=? AND status='SUCCEEDED' AND seq>? AND seq<=?)",Boolean.class,r.get("session_id"),r.get("generation"),seq,r.get("source_to")));}
    public void start(UUID id,UUID worker,long epoch,long to,boolean more){db.update("UPDATE aichat.ai_extraction_reservations SET status='RUNNING',worker_id=?,epoch=?,attempt=attempt+1,fence=fence+1,claim_to_seq=?,has_more=?,lease_until=least(clock_timestamp()+interval '60 seconds',deadline_at),error_code=NULL WHERE id=?",worker,epoch,to,more,id);}
    public Map<String,Object> source(Map<String,Object> r,UUID source){long after=r.get("cursor_seq")==null?((Number)r.get("source_from")).longValue()-1:((Number)r.get("cursor_seq")).longValue();return one("SELECT m.id,m.body,m.session_id,m.created_at AS source_at,m.turn_id AS job_id,j.seq,j.generation FROM aichat.ai_messages m JOIN aichat.ai_jobs j ON j.id=m.turn_id WHERE m.id=? AND m.session_id=? AND j.generation=? AND j.status='SUCCEEDED' AND m.role='USER' AND j.seq>? AND j.seq<=?",source,r.get("session_id"),r.get("generation"),after,r.get("claim_to_seq"));}
    public void stage(UUID id,UUID user,long fence,UUID source,String type,String value,String hash){db.update("INSERT INTO memory.staging(id,reservation_id,student_id,fence,message_id,type,value,fingerprint) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",UUID.randomUUID(),id,user,fence,source,type,value,hash);}
    public List<Map<String,Object>> staged(UUID id,long fence){return db.queryForList("SELECT * FROM memory.staging WHERE reservation_id=? AND fence=? ORDER BY created_at,id",id,fence);}
    public void finish(Map<String,Object> r){boolean more=(Boolean)r.get("has_more");db.update("UPDATE aichat.ai_extraction_reservations SET status=?,cursor_seq=claim_to_seq,attempt=CASE WHEN ? THEN 0 ELSE attempt END,lease_until=NULL,completed_at=CASE WHEN ? THEN NULL ELSE clock_timestamp() END WHERE id=?",more?"RESERVED":"SUCCEEDED",more,more,r.get("id"));db.update("DELETE FROM memory.staging WHERE reservation_id=?",r.get("id"));}
    public void invalidate(UUID id,String reason){db.update("UPDATE aichat.ai_extraction_reservations SET status='INVALIDATED',lease_until=NULL,error_code=? WHERE id=?",reason,id);db.update("DELETE FROM memory.staging WHERE reservation_id=?",id);}
    public List<UUID> expiredJobs(){return db.queryForList("SELECT id FROM aichat.ai_extraction_reservations WHERE status IN ('RESERVED','RUNNING','RETRY_WAIT') AND (deadline_at<=clock_timestamp() OR (status='RUNNING' AND lease_until<=clock_timestamp())) LIMIT 20",UUID.class);}
    public void retry(Map<String,Object> r){boolean fail=((Number)r.get("attempt")).intValue()>=3||!((Timestamp)r.get("deadline_at")).toInstant().isAfter(now());db.update("UPDATE aichat.ai_extraction_reservations SET status=?,lease_until=NULL,error_code=?,available_at=clock_timestamp()+interval '2 seconds' WHERE id=?",fail?"FAILED":"RETRY_WAIT",fail?"LIMIT_EXCEEDED":"LEASE_EXPIRED",r.get("id"));db.update("DELETE FROM memory.staging WHERE reservation_id=?",r.get("id"));}
    public long count(UUID user){return db.queryForObject("SELECT count(*) FROM memory.memories WHERE student_id=? AND status IN ('ACTIVE','CONFLICT')",Long.class,user);}
}
