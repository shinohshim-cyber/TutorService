package com.tutorservice.aichat.repository;

import com.tutorservice.aichat.dto.AiDtos.*;
import com.tutorservice.aichat.entity.*;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.AuthPrincipal;
import java.util.*;
import org.springframework.jdbc.core.*;
import org.springframework.stereotype.Repository;

@Repository
public class AiRepository {
    private final JdbcTemplate db;
    public AiRepository(JdbcTemplate db) { this.db=db; }
    private static final RowMapper<AiSession> SESSION=(r,n)->new AiSession(r.getObject("id",UUID.class),r.getObject("thread_id",UUID.class),r.getString("title"),r.getString("status"),r.getTimestamp("created_at").toInstant().toString(),r.getLong("next_seq"),r.getLong("fence"),r.getObject("active_turn",UUID.class),r.getBoolean("leased"));
    private static final RowMapper<Message> MESSAGE=(r,n)->new Message(r.getObject("id",UUID.class),r.getLong("message_seq"),r.getString("role"),r.getString("body"),r.getObject("client_message_id",UUID.class),r.getString("turn_status"),r.getTimestamp("created_at").toInstant().toString(),r.getObject("turn_id",UUID.class));
    public void student(AuthPrincipal actor,boolean lock) {
        var rows=db.queryForList("SELECT role,status,session_version FROM identity.users WHERE id=?"+(lock?" FOR UPDATE":""),actor.userId());
        if(rows.isEmpty()||!"ACTIVE".equals(rows.getFirst().get("status"))||((Number)rows.getFirst().get("session_version")).longValue()!=actor.version()) throw ApiException.unauthorized();
        if(!"STUDENT".equals(rows.getFirst().get("role"))) throw new ApiException(403,"STUDENT_ONLY","학생 전용 기능입니다.");
    }
    public AiSession session(UUID user,UUID id,boolean lock) {
        return db.query("SELECT *,coalesce(lease_until>clock_timestamp(),false) AS leased FROM aichat.ai_sessions WHERE student_id=? AND id=? AND status IN ('OPEN','CLOSED')"+(lock?" FOR UPDATE":""),SESSION,user,id).stream().findFirst().orElseThrow(ApiException::missing);
    }
    public AiSession create(UUID user,String title) {
        UUID id=UUID.randomUUID();db.update("INSERT INTO aichat.ai_sessions(id,student_id,thread_id,title) VALUES (?,?,?,?)",id,user,UUID.randomUUID(),title);return session(user,id,false);
    }
    public List<AiSession> sessions(UUID user,UUID cursor,int limit) { return db.query("SELECT *,coalesce(lease_until>clock_timestamp(),false) AS leased FROM aichat.ai_sessions WHERE student_id=? AND id>? AND status IN ('OPEN','CLOSED') ORDER BY id LIMIT ?",SESSION,user,cursor,limit+1); }
    public Optional<AiTurn> attempt(UUID session,UUID client) {
        return db.query("SELECT * FROM aichat.ai_turns WHERE session_id=? AND client_message_id=?",(r,n)->new AiTurn(r.getObject("id",UUID.class),r.getString("request_hash"),r.getString("status"),r.getLong("fence")),session,client).stream().findFirst();
    }
    public void start(AiSession s,UUID turn,UUID client,String hash,String question,boolean fresh) {
        if(s.active()!=null) db.update("UPDATE aichat.ai_turns SET status='FAILED',error_code='LEASE_EXPIRED' WHERE id=? AND status='RUNNING'",s.active());
        long fence=s.fence()+1;
        if(fresh) db.update("INSERT INTO aichat.ai_turns(id,session_id,client_message_id,request_hash,status,fence) VALUES (?,?,?,?,'RUNNING',?)",turn,s.id(),client,hash,fence);
        else db.update("UPDATE aichat.ai_turns SET status='RUNNING',fence=?,error_code=NULL WHERE id=?",fence,turn);
        if(fresh) message(s.id(),turn,s.seq(),"USER",question);
        db.update("UPDATE aichat.ai_sessions SET active_turn=?,fence=?,lease_until=now()+interval '120 seconds',next_seq=next_seq+? WHERE id=?",turn,fence,fresh?1:0,s.id());
        event(s.id(),turn,fence,"AI_TURN_REQUESTED");
    }
    private void message(UUID session,UUID turn,long seq,String role,String body) { db.update("INSERT INTO aichat.ai_messages(id,session_id,turn_id,message_seq,role,body) VALUES (?,?,?,?,?,?)",UUID.randomUUID(),session,turn,seq,role,body); }
    public void complete(AiSession s,UUID turn,long fence,String answer) {
        message(s.id(),turn,s.seq(),"ASSISTANT",answer);
        db.update("UPDATE aichat.ai_turns SET status='SUCCEEDED' WHERE id=? AND fence=?",turn,fence);
        db.update("UPDATE aichat.ai_sessions SET active_turn=NULL,lease_until=NULL,next_seq=next_seq+1 WHERE id=?",s.id());event(s.id(),turn,fence,"AI_TURN_SUCCEEDED");
    }
    public void fail(UUID session,UUID turn,long fence) {
        db.update("UPDATE aichat.ai_turns SET status='FAILED',error_code='MODEL_UNAVAILABLE' WHERE id=? AND fence=? AND status='RUNNING'",turn,fence);
        db.update("UPDATE aichat.ai_sessions SET active_turn=NULL,lease_until=NULL WHERE id=? AND active_turn=? AND fence=?",session,turn,fence);
        event(session,turn,fence,"AI_TURN_FAILED");
    }
    private void event(UUID session,UUID turn,long fence,String type) { db.update("INSERT INTO aichat.ai_outbox_events(id,session_id,turn_id,fence,type) VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",UUID.randomUUID(),session,turn,fence,type); }
    public void close(UUID session) { db.update("UPDATE aichat.ai_sessions SET status='CLOSED' WHERE id=?",session); }
    public List<Message> messages(UUID session,long after,int limit) { return db.query("SELECT m.*,t.client_message_id,t.status AS turn_status FROM aichat.ai_messages m JOIN aichat.ai_turns t ON t.id=m.turn_id WHERE m.session_id=? AND m.message_seq>? ORDER BY m.message_seq LIMIT ?",MESSAGE,session,after,limit+1); }
    public List<Message> turnMessages(UUID turn) { return db.query("SELECT m.*,t.client_message_id,t.status AS turn_status FROM aichat.ai_messages m JOIN aichat.ai_turns t ON t.id=m.turn_id WHERE m.turn_id=? ORDER BY m.message_seq",MESSAGE,turn); }
    public List<Context> history(UUID session) {
        var rows=db.query("SELECT m.role,m.body FROM aichat.ai_messages m JOIN aichat.ai_turns t ON t.id=m.turn_id WHERE m.session_id=? AND t.status='SUCCEEDED' ORDER BY m.message_seq DESC LIMIT 4",(r,n)->new Context(r.getString("role"),r.getString("body")),session);
        Collections.reverse(rows);int bytes=0;var result=new LinkedList<Context>();
        for(int i=rows.size()-2;i>=0;i-=2) { int size=(rows.get(i).content()+rows.get(i+1).content()).getBytes(java.nio.charset.StandardCharsets.UTF_8).length;if(bytes+size>600) break;result.addFirst(rows.get(i+1));result.addFirst(rows.get(i));bytes+=size; }return result;
    }
}
