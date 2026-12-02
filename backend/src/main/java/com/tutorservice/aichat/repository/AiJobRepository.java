package com.tutorservice.aichat.repository;
import com.tutorservice.aichat.entity.AiJob;
import com.tutorservice.aichat.dto.AiDtos.Context;
import com.tutorservice.aichat.dto.JobDtos.Registered;
import com.tutorservice.common.web.ApiException;
import java.time.*;
import java.util.*;
import org.springframework.jdbc.core.*;
import org.springframework.stereotype.Repository;
import com.tutorservice.memory.repository.LongMemoryRepository;
import com.tutorservice.memory.service.MemoryPolicy;
@Repository
public class AiJobRepository {
    private final JdbcTemplate db;
    private final LongMemoryRepository memories;
    public AiJobRepository(JdbcTemplate db,LongMemoryRepository memories) { this.db=db;this.memories=memories; }
    public long lockControl(UUID user){return memories.control(user);}
    public boolean currentEpoch(UUID job){return memories.epochValid(job);}
    private static Instant instant(java.sql.ResultSet r,String k) throws java.sql.SQLException { var t=r.getTimestamp(k);return t==null?null:t.toInstant(); }
    public static final RowMapper<AiJob> JOB=(r,n)->new AiJob(r.getObject("id",UUID.class),r.getObject("session_id",UUID.class),r.getLong("seq"),r.getLong("generation"),r.getString("status"),r.getInt("attempt"),r.getLong("fence"),r.getObject("worker_id",UUID.class),instant(r,"lease_until"),instant(r,"available_at"),instant(r,"deadline_at"),r.getObject("answer_id",UUID.class),r.getString("result_hash"),r.getString("error_code"),r.getLong("preview_seq"));
    public AiJob get(UUID id,boolean lock) { return db.query("SELECT * FROM aichat.ai_jobs WHERE id=?"+(lock?" FOR UPDATE":""),JOB,id).stream().findFirst().orElseThrow(ApiException::missing); }
    public UUID owner(UUID session) { return db.query("SELECT student_id FROM aichat.ai_sessions WHERE id=?",(r,n)->r.getObject(1,UUID.class),session).stream().findFirst().orElseThrow(ApiException::missing); }
    public boolean lockUser(UUID id) { return db.query("SELECT status FROM identity.users WHERE id=? FOR UPDATE",(r,n)->r.getString(1),id).stream().findFirst().map("ACTIVE"::equals).orElse(false); }
    public Map<String,Object> lockSession(UUID id) { var rows=db.queryForList("SELECT * FROM aichat.ai_sessions WHERE id=? FOR UPDATE",id);if(rows.isEmpty()) throw ApiException.missing();return rows.getFirst(); }
    public Instant now() { return db.queryForObject("SELECT clock_timestamp()",java.sql.Timestamp.class).toInstant(); }
    public void event(AiJob j,String type) { db.update("INSERT INTO aichat.ai_outbox_events(id,session_id,turn_id,type,fence) VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",UUID.randomUUID(),j.sessionId(),j.id(),type,j.fence()); }
    public void terminal(AiJob j,String status,String error) {
        db.update("DELETE FROM aichat.ai_checkpoint_candidates WHERE job_id=?",j.id());
        db.update("INSERT INTO aichat.ai_context_heads(session_id,generation,completed_at,expires_at) VALUES (?,?,clock_timestamp(),clock_timestamp()+interval '24 hours') ON CONFLICT(session_id) DO UPDATE SET completed_at=clock_timestamp(),expires_at=clock_timestamp()+interval '24 hours'",j.sessionId(),j.generation());
        db.update("UPDATE aichat.ai_jobs SET status=?,error_code=?,lease_until=NULL WHERE id=?",status,error,j.id());
        db.update("UPDATE aichat.ai_turns SET status=?,error_code=? WHERE id=?",status,error,j.id());
        db.update("UPDATE aichat.ai_sessions SET active_job=NULL,lease_until=NULL WHERE id=? AND active_job=?",j.sessionId(),j.id());
        db.update("UPDATE aichat.ai_outbox_events SET status='DELIVERED' WHERE turn_id=? AND type='AI_TURN_REQUESTED'",j.id());
        event(j,"AI_TURN_"+status);
        if(status.equals("FAILED")) db.update("INSERT INTO aichat.ai_dead_letters(job_id,error_code) VALUES (?,?) ON CONFLICT DO NOTHING",j.id(),error);
        memories.scheduleClosed(j.sessionId());
    }
    public boolean visible(UUID user,UUID session) { return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM aichat.ai_sessions s JOIN identity.users u ON u.id=s.student_id WHERE s.id=? AND s.student_id=? AND s.status IN ('OPEN','CLOSED') AND u.status='ACTIVE' AND u.role='STUDENT')",Boolean.class,session,user)); }
    public List<AiJob> list(UUID session) { return db.query("SELECT * FROM aichat.ai_jobs WHERE session_id=? ORDER BY seq DESC LIMIT 100",JOB,session); }
    public long pendingCount(UUID user) {return db.queryForObject("SELECT count(*) FROM aichat.ai_jobs j JOIN aichat.ai_sessions s ON s.id=j.session_id WHERE s.student_id=? AND j.status IN ('QUEUED','RUNNING','RETRY_WAIT')",Long.class,user);}
    public Registered enqueue(UUID session,UUID client,String hash,String body,Map<String,Object> s) {
        db.update("INSERT INTO aichat.ai_context_heads(session_id,generation) VALUES (?,?) ON CONFLICT DO NOTHING",session,((Number)s.get("generation")).longValue());
        db.update("UPDATE aichat.ai_context_heads SET config=CASE WHEN expires_at<=clock_timestamp() THEN NULL ELSE config END,expires_at=NULL WHERE session_id=?",session);
        UUID id=UUID.randomUUID(),message=UUID.randomUUID();long seq=((Number)s.get("next_job_seq")).longValue(),generation=((Number)s.get("generation")).longValue();
        db.update("INSERT INTO aichat.ai_turns(id,session_id,client_message_id,request_hash,status,fence) VALUES (?,?,?,?,'QUEUED',0)",id,session,client,hash);
        db.update("INSERT INTO aichat.ai_jobs(id,session_id,seq,generation,status) VALUES (?,?,?,?,'QUEUED')",id,session,seq,generation);
        db.update("INSERT INTO aichat.ai_messages(id,session_id,turn_id,message_seq,role,body) VALUES (?,?,?,?,'USER',?)",message,session,id,((Number)s.get("next_seq")).longValue(),body);
        db.update("UPDATE aichat.ai_sessions SET next_seq=next_seq+1,next_job_seq=next_job_seq+1 WHERE id=?",session);event(get(id,false),"AI_TURN_REQUESTED");return new Registered(id,message,"QUEUED");
    }
    public boolean hasEarlier(AiJob j) {return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS(SELECT 1 FROM aichat.ai_jobs WHERE session_id=? AND seq<? AND status NOT IN ('SUCCEEDED','FAILED','CANCELLED'))",Boolean.class,j.sessionId(),j.seq()));}
    public AiJob start(AiJob j,Map<String,Object> s,UUID worker) {
        long fence=((Number)s.get("fence")).longValue()+1;
        db.update("UPDATE aichat.ai_jobs SET status='RUNNING',attempt=attempt+1,fence=?,worker_id=?,lease_until=clock_timestamp()+interval '60 seconds',preview_seq=0,error_code=NULL WHERE id=?",fence,worker,j.id());
        db.update("UPDATE aichat.ai_jobs SET context_epoch=(SELECT epoch FROM memory.student_controls WHERE student_id=?) WHERE id=?",s.get("student_id"),j.id());
        db.update("UPDATE aichat.ai_turns SET status='RUNNING',fence=?,error_code=NULL WHERE id=?",fence,j.id());db.update("UPDATE aichat.ai_sessions SET active_job=?,fence=? WHERE id=?",j.id(),fence,j.sessionId());return get(j.id(),false);
    }
    public List<Context> history(AiJob j) {
        var rows=db.query("SELECT m.role,m.body FROM aichat.ai_messages m JOIN aichat.ai_turns t ON t.id=m.turn_id LEFT JOIN aichat.ai_jobs p ON p.id=t.id WHERE m.session_id=? AND t.status='SUCCEEDED' AND (p.id IS NULL OR p.seq<?) ORDER BY coalesce(p.seq,0) DESC,t.created_at DESC,t.id DESC,CASE WHEN m.role='ASSISTANT' THEN 0 ELSE 1 END LIMIT 4",(x,n)->new Context(x.getString(1),x.getString(2)),j.sessionId(),j.seq());
        Collections.reverse(rows);int bytes=0;var result=new LinkedList<Context>();for(int i=rows.size()-2;i>=0;i-=2) {int size=(rows.get(i).content()+rows.get(i+1).content()).getBytes(java.nio.charset.StandardCharsets.UTF_8).length;if(bytes+size>600) break;bytes+=size;result.addFirst(rows.get(i+1));result.addFirst(rows.get(i));}return result;
    }
    public void heartbeat(UUID id) {db.update("UPDATE aichat.ai_jobs SET lease_until=least(clock_timestamp()+interval '60 seconds',deadline_at) WHERE id=?",id);}
    public void complete(AiJob j,Map<String,Object> s,String answer,String hash) {
        UUID id=UUID.randomUUID();db.update("INSERT INTO aichat.ai_messages(id,session_id,turn_id,message_seq,role,body) VALUES (?,?,?,?,'ASSISTANT',?)",id,j.sessionId(),j.id(),((Number)s.get("next_seq")).longValue(),answer);
        db.update("UPDATE aichat.ai_jobs SET answer_id=?,result_hash=? WHERE id=?",id,hash,j.id());db.update("UPDATE aichat.ai_sessions SET next_seq=next_seq+1 WHERE id=?",j.sessionId());terminal(j,"SUCCEEDED",null);
    }
    public void retry(AiJob j,String error,long delayMs) {
        db.update("UPDATE aichat.ai_jobs SET status='RETRY_WAIT',lease_until=NULL,error_code=?,available_at=clock_timestamp()+(? * interval '1 millisecond') WHERE id=?",error,delayMs,j.id());db.update("UPDATE aichat.ai_turns SET status='RETRY_WAIT',error_code=? WHERE id=?",error,j.id());db.update("UPDATE aichat.ai_sessions SET active_job=NULL WHERE id=? AND active_job=?",j.sessionId(),j.id());db.update("UPDATE aichat.ai_outbox_events SET status='PENDING',published_at=NULL WHERE turn_id=? AND type='AI_TURN_REQUESTED'",j.id());
    }
    public void previewed(UUID id,long seq) {db.update("UPDATE aichat.ai_jobs SET preview_seq=? WHERE id=?",seq,id);}
    public void markDeleting(UUID session,Map<String,Object> s) {
        invalidateContextEvents(session);
        db.update("UPDATE aichat.ai_context_heads SET config=NULL WHERE session_id=?",session);
        db.update("INSERT INTO aichat.ai_checkpoint_cleanup(session_id,generation) VALUES (?,?) ON CONFLICT DO NOTHING",session,((Number)s.get("generation")).longValue()+1);
        db.update("UPDATE aichat.ai_sessions SET status='DELETING',generation=generation+1,fence=fence+1,active_job=NULL,active_turn=NULL,lease_until=NULL WHERE id=?",session);
        for(var j:db.query("SELECT * FROM aichat.ai_jobs WHERE session_id=? ORDER BY seq FOR UPDATE",JOB,session)) if(!j.terminal()) terminal(j,"CANCELLED","SESSION_DELETED");
        db.update("UPDATE aichat.ai_turns SET status='CANCELLED',error_code='SESSION_DELETED' WHERE session_id=? AND status IN ('QUEUED','RUNNING','RETRY_WAIT')",session);
        db.update("INSERT INTO aichat.ai_tombstones(session_id,generation) VALUES (?,?) ON CONFLICT DO NOTHING",session,((Number)s.get("generation")).longValue()+1);db.update("INSERT INTO aichat.ai_cleanup(session_id) VALUES (?) ON CONFLICT DO NOTHING",session);
        sourceRemoved(session,(UUID)s.get("student_id"));
    }
    public void cleanupData(UUID id) {
        db.query("SELECT * FROM aichat.ai_jobs WHERE session_id=? ORDER BY seq FOR UPDATE",JOB,id);db.update("DELETE FROM aichat.ai_messages WHERE session_id=?",id);db.update("UPDATE aichat.ai_turns SET request_hash=repeat('0',64) WHERE session_id=?",id);db.update("UPDATE aichat.ai_jobs SET result_hash=NULL WHERE session_id=?",id);db.update("UPDATE aichat.ai_sessions SET title='삭제된 상담',status='DELETED' WHERE id=?",id);db.update("UPDATE aichat.ai_cleanup SET status='DONE',completed_at=clock_timestamp() WHERE session_id=?",id);
    }
    public List<UUID> expired() {return db.queryForList("SELECT id FROM aichat.ai_jobs WHERE status NOT IN ('SUCCEEDED','FAILED','CANCELLED') AND (deadline_at<=clock_timestamp() OR (status='RUNNING' AND lease_until<=clock_timestamp())) ORDER BY created_at LIMIT 20",UUID.class);}
    public List<UUID> inactive() {return db.queryForList("SELECT s.id FROM aichat.ai_sessions s JOIN identity.users u ON u.id=s.student_id WHERE u.status='DELETED' AND s.status IN ('OPEN','CLOSED') LIMIT 20",UUID.class);}
    public List<UUID> pendingCleanup() {return db.queryForList("SELECT session_id FROM aichat.ai_cleanup WHERE status='PENDING' LIMIT 20",UUID.class);}
    public Map<String,Object> metrics() {return Map.of("states",db.queryForList("SELECT status,count(*) AS count FROM aichat.ai_jobs GROUP BY status"),"pendingOutbox",db.queryForObject("SELECT count(*) FROM aichat.ai_outbox_events WHERE status<>'DELIVERED'",Long.class),"pendingCleanup",db.queryForObject("SELECT count(*) FROM aichat.ai_cleanup WHERE status='PENDING'",Long.class),"expiredLeases",db.queryForObject("SELECT count(*) FROM aichat.ai_jobs WHERE status='RUNNING' AND lease_until<=clock_timestamp()",Long.class),"deadLetters",db.queryForObject("SELECT count(*) FROM aichat.ai_dead_letters",Long.class));}
    public Map<String,Object> claimEvent(UUID lease) {
        var rows=db.queryForList("SELECT e.* FROM aichat.ai_outbox_events e JOIN aichat.ai_jobs j ON j.id=e.turn_id WHERE (e.status='PENDING' OR (e.status='LEASED' AND e.lease_until<clock_timestamp()) OR (e.status='SENT' AND e.published_at<clock_timestamp()-interval '30 seconds')) AND (e.type<>'AI_TURN_REQUESTED' OR (j.status IN ('QUEUED','RETRY_WAIT') AND j.available_at<=clock_timestamp())) ORDER BY e.created_at,e.id LIMIT 1 FOR UPDATE OF e SKIP LOCKED");
        if(rows.isEmpty()) return null;var e=rows.getFirst();db.update("UPDATE aichat.ai_outbox_events SET status='LEASED',lease_token=?,lease_until=clock_timestamp()+interval '30 seconds',attempts=attempts+1 WHERE id=?",lease,e.get("id"));return e;
    }
    public void eventSent(UUID id,UUID lease,boolean request) {db.update("UPDATE aichat.ai_outbox_events SET status=?,published_at=clock_timestamp(),lease_until=NULL WHERE id=? AND status='LEASED' AND lease_token=?",request?"SENT":"DELIVERED",id,lease);}
    public void eventRetry(UUID id,UUID lease) {db.update("UPDATE aichat.ai_outbox_events SET status='PENDING',lease_until=NULL WHERE id=? AND status='LEASED' AND lease_token=?",id,lease);}
    public List<Map<String,Object>> unpublishedDeadLetters() {return db.queryForList("SELECT * FROM aichat.ai_dead_letters WHERE published_at IS NULL LIMIT 20");}
    public void acceptCheckpoint(AiJob job,String checkpoint,String hash) {
        if(checkpoint==null) return;
        int updated=db.update("UPDATE aichat.ai_context_heads h SET config=c.config,generation=?,memory_epoch=j.context_epoch FROM aichat.ai_checkpoint_candidates c JOIN aichat.ai_jobs j ON j.id=c.job_id WHERE h.session_id=? AND c.job_id=? AND c.attempt=? AND c.fence=? AND c.answer_hash=? AND c.config->'configurable'->>'checkpoint_id'=?",job.generation(),job.sessionId(),job.id(),job.attempt(),job.fence(),hash,checkpoint);
        if(updated!=1) throw new ApiException(409,"CHECKPOINT_CONFLICT","작업의 현재 상태를 확인해 주세요.");
        if(Boolean.TRUE.equals(db.queryForObject("SELECT coalesce((config->'context_meta'->>'corrected')::boolean,false) FROM aichat.ai_context_heads WHERE session_id=?",Boolean.class,job.sessionId()))) invalidateContextEvents(job.sessionId());
        for(String kind:List.of("COMPRESSED","CORRECTED","FALLBACK")) {
            String flag=switch(kind){case "COMPRESSED"->"compressed";case "CORRECTED"->"corrected";default->"fallback";};
            UUID event=UUID.randomUUID();
            int inserted=db.update("INSERT INTO aichat.ai_context_events(id,session_id,job_id,generation,kind,revision,source_from,source_to,summary_hash,lineage_hash,source_refs,estimated_before,estimated_after) SELECT ?,session_id,?,?,?,(config->'context_meta'->>'revision')::bigint,(config->'context_meta'->>'sourceFrom')::bigint,(config->'context_meta'->>'sourceTo')::bigint,config->'context_meta'->>'summaryHash',config->'context_meta'->>'lineageHash',config->'context_meta'->'sourceRefs',(config->'context_meta'->>'before')::integer,(config->'context_meta'->>'after')::integer FROM aichat.ai_context_heads WHERE session_id=? AND coalesce((config->'context_meta'->>?)::boolean,false) ON CONFLICT DO NOTHING",event,job.id(),job.generation(),kind,job.sessionId(),flag);
            if(inserted==1&&kind.equals("COMPRESSED"))db.update("INSERT INTO aichat.ai_extraction_reservations(id,event_id,session_id,generation,source_from,source_to) SELECT ?,id,session_id,generation,source_from,source_to FROM aichat.ai_context_events WHERE id=? ON CONFLICT DO NOTHING",UUID.randomUUID(),event);
        }
    }
    public void invalidateContextEvents(UUID session) {
        db.update("UPDATE aichat.ai_context_events SET valid=false WHERE session_id=?",session);
        db.update("UPDATE aichat.ai_extraction_reservations SET status='INVALIDATED' WHERE session_id=?",session);
    }
    public void resetContext(UUID session,Map<String,Object> s) {
        long generation=((Number)s.get("generation")).longValue()+1;
        db.update("UPDATE aichat.ai_sessions SET generation=?,fence=fence+1,active_job=NULL,active_turn=NULL,lease_until=NULL WHERE id=?",generation,session);
        for(var job:db.query("SELECT * FROM aichat.ai_jobs WHERE session_id=? ORDER BY seq FOR UPDATE",JOB,session)) if(!job.terminal())terminal(job,"CANCELLED","CONTEXT_INVALIDATED");
        db.update("INSERT INTO aichat.ai_context_heads(session_id,generation) VALUES (?,?) ON CONFLICT(session_id) DO UPDATE SET generation=EXCLUDED.generation,config=NULL",session,generation);
        invalidateContextEvents(session);
        db.update("INSERT INTO aichat.ai_context_events(id,session_id,generation,kind,revision,source_from,source_to) VALUES (?,?,?,'RESET',?,0,0)",UUID.randomUUID(),session,generation,((Number)s.get("next_job_seq")).longValue());
        sourceRemoved(session,(UUID)s.get("student_id"));
    }
    private void sourceRemoved(UUID session,UUID user){
        if(memories.pruneSession(session)>0){
            for(var m:memories.owned(user)){var evidence=memories.evidenceTime((UUID)m.get("id"));if(Boolean.TRUE.equals(m.get("manual"))&&m.get("manual_at")!=null){var manual=((java.sql.Timestamp)m.get("manual_at")).toInstant();if(evidence==null||manual.isAfter(evidence))evidence=manual;}if(evidence!=null)memories.shorten((UUID)m.get("id"),evidence,MemoryPolicy.days((String)m.get("type")));}
            memories.bump(user,null);invalidateStudentContext(user);
        }
    }
    public void invalidateStudentContext(UUID user){
        var sessions=db.queryForList("SELECT id FROM aichat.ai_sessions WHERE student_id=? ORDER BY id FOR UPDATE",user);
        for(var row:sessions){UUID id=(UUID)row.get("id");db.update("UPDATE aichat.ai_context_heads SET config=NULL WHERE session_id=?",id);for(var j:db.query("SELECT * FROM aichat.ai_jobs WHERE session_id=? AND status='RUNNING' ORDER BY seq FOR UPDATE",JOB,id))terminal(j,"CANCELLED","MEMORY_CHANGED");}
    }
    public void deadLetterPublished(UUID id) {db.update("UPDATE aichat.ai_dead_letters SET published_at=clock_timestamp() WHERE job_id=?",id);}
}
