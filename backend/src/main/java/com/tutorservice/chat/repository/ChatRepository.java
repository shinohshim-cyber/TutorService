package com.tutorservice.chat.repository;

import com.tutorservice.chat.entity.*;
import com.tutorservice.chat.dto.ChatDtos.*;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.AuthPrincipal;
import java.util.*;
import org.springframework.jdbc.core.*;
import org.springframework.stereotype.Repository;

@Repository
public class ChatRepository {
    private final JdbcTemplate jdbc;
    public ChatRepository(JdbcTemplate jdbc) { this.jdbc=jdbc; }
    private static UUID uuid(java.sql.ResultSet r,String key) throws java.sql.SQLException { return r.getObject(key,UUID.class); }
    public static final RowMapper<ChatMessage> MESSAGE=(r,n)->new ChatMessage(uuid(r,"id"),uuid(r,"room_id"),r.getLong("room_seq"),uuid(r,"sender_id"),uuid(r,"client_message_id"),r.getString("body"),uuid(r,"reply_to_id"),r.getTimestamp("created_at").toInstant());
    private static final RowMapper<ChatRoom> ROOM=(r,n)->new ChatRoom(uuid(r,"id"),uuid(r,"relation_id"),uuid(r,"teacher_id"),uuid(r,"student_id"),r.getLong("next_seq"),r.getTimestamp("created_at").toInstant());
    public record Relation(UUID id,UUID teacher,UUID student) {}
    public Relation relation(UUID id,boolean lock) {
        return jdbc.query("SELECT * FROM identity.teacher_student_relations WHERE id=? AND status='ACTIVE'"+(lock?" FOR UPDATE":""),(r,n)->new Relation(uuid(r,"id"),uuid(r,"teacher_id"),uuid(r,"student_id")),id).stream().findFirst().orElseThrow(ApiException::missing);
    }
    public void lockUsers(AuthPrincipal auth,UUID teacher,UUID student) {
        var rows=jdbc.queryForList("SELECT id,status,session_version FROM identity.users WHERE id IN (?,?) ORDER BY id FOR UPDATE",teacher,student);
        if(rows.size()!=2||rows.stream().anyMatch(r->!"ACTIVE".equals(r.get("status")))) throw ApiException.missing();
        var actor=rows.stream().filter(r->auth.userId().equals(r.get("id"))).findFirst().orElseThrow(ApiException::missing);
        if(((Number)actor.get("session_version")).longValue()!=auth.version()) throw ApiException.unauthorized();
    }
    public ChatRoom room(UUID id,boolean lock) { return jdbc.query("SELECT * FROM chat.chat_rooms WHERE id=?"+(lock?" FOR UPDATE":""),ROOM,id).stream().findFirst().orElseThrow(ApiException::missing); }
    public Optional<ChatRoom> byRelation(UUID id) { return jdbc.query("SELECT * FROM chat.chat_rooms WHERE relation_id=?",ROOM,id).stream().findFirst(); }
    public ChatRoom create(Relation r) {
        UUID id=UUID.randomUUID();jdbc.update("INSERT INTO chat.chat_rooms(id,relation_id,teacher_id,student_id) VALUES (?,?,?,?)",id,r.id(),r.teacher(),r.student());
        jdbc.update("INSERT INTO chat.chat_members(room_id,user_id) VALUES (?,?),(?,?)",id,r.teacher(),id,r.student());return room(id,false);
    }
    public boolean accessible(UUID room,UUID user) {
        return Boolean.TRUE.equals(jdbc.queryForObject("SELECT EXISTS(SELECT 1 FROM chat.chat_rooms c JOIN identity.teacher_student_relations r ON r.id=c.relation_id JOIN identity.users t ON t.id=c.teacher_id JOIN identity.users s ON s.id=c.student_id WHERE c.id=? AND (c.teacher_id=? OR c.student_id=?) AND r.status='ACTIVE' AND t.status='ACTIVE' AND s.status='ACTIVE')",Boolean.class,room,user,user));
    }
    public List<ChatRoom> rooms(UUID user,UUID after,int limit) {
        return jdbc.query("SELECT c.* FROM chat.chat_rooms c JOIN identity.teacher_student_relations r ON r.id=c.relation_id JOIN identity.users t ON t.id=c.teacher_id JOIN identity.users s ON s.id=c.student_id WHERE (c.teacher_id=? OR c.student_id=?) AND c.id>? AND r.status='ACTIVE' AND t.status='ACTIVE' AND s.status='ACTIVE' ORDER BY c.id LIMIT ?",ROOM,user,user,after,limit+1);
    }
    public RoomView view(ChatRoom r,UUID user) {
        UUID partner=user.equals(r.teacherId())?r.studentId():r.teacherId();
        String name=jdbc.queryForObject("SELECT name FROM identity.users WHERE id=?",String.class,partner);
        long read=readSeq(r.id(),user),peer=readSeq(r.id(),partner);
        long unread=jdbc.queryForObject("SELECT count(*) FROM chat.chat_messages WHERE room_id=? AND sender_id<>? AND room_seq>?",Long.class,r.id(),user,read);
        var last=jdbc.query("SELECT * FROM chat.chat_messages WHERE room_id=? ORDER BY room_seq DESC LIMIT 1",MESSAGE,r.id()).stream().findFirst().orElse(null);
        return new RoomView(r.id(),r.relationId(),r.teacherId(),r.studentId(),name,r.nextSeq()-1,read,peer,unread,last==null?null:com.tutorservice.chat.dto.MessageView.of(last));
    }
    public long readSeq(UUID room,UUID user) { return jdbc.queryForObject("SELECT last_read_seq FROM chat.chat_members WHERE room_id=? AND user_id=?",Long.class,room,user); }
    public Optional<ChatMessage> existing(UUID room,UUID sender,UUID key) { return jdbc.query("SELECT * FROM chat.chat_messages WHERE room_id=? AND sender_id=? AND client_message_id=?",MESSAGE,room,sender,key).stream().findFirst(); }
    public String hash(UUID id) { return jdbc.queryForObject("SELECT request_hash FROM chat.chat_messages WHERE id=?",String.class,id); }
    public Optional<ChatMessage> message(UUID room,UUID id) { return jdbc.query("SELECT * FROM chat.chat_messages WHERE room_id=? AND id=?",MESSAGE,room,id).stream().findFirst(); }
    public ChatMessage insert(ChatRoom room,UUID sender,UUID client,String body,UUID reply,String hash) {
        UUID id=UUID.randomUUID();long seq=room.nextSeq();
        jdbc.update("INSERT INTO chat.chat_messages(id,room_id,sender_id,client_message_id,request_hash,room_seq,reply_to_id,body) VALUES (?,?,?,?,?,?,?,?)",id,room.id(),sender,client,hash,seq,reply,body);
        jdbc.update("UPDATE chat.chat_rooms SET next_seq=next_seq+1 WHERE id=?",room.id());
        UUID event=event(room.id(),id,sender,seq,"CHAT_MESSAGE");UUID recipient=sender.equals(room.teacherId())?room.studentId():room.teacherId();
        jdbc.update("INSERT INTO common.notifications(id,recipient_id,source_event_id,room_id,message_id) VALUES (?,?,?,?,?) ON CONFLICT(recipient_id,source_event_id) DO NOTHING",UUID.randomUUID(),recipient,event,room.id(),id);
        return message(room.id(),id).orElseThrow();
    }
    public UUID event(UUID room,UUID message,UUID actor,long seq,String type) {
        UUID id=UUID.randomUUID();jdbc.update("INSERT INTO common.outbox_events(id,room_id,message_id,actor_id,room_seq,type) VALUES (?,?,?,?,?,?)",id,room,message,actor,seq,type);return id;
    }
    public List<ChatMessage> messages(UUID room,long seq,boolean after,int limit) {
        return jdbc.query("SELECT * FROM chat.chat_messages WHERE room_id=? AND room_seq "+(after?">":"<")+" ? ORDER BY room_seq "+(after?"ASC":"DESC")+" LIMIT ?",MESSAGE,room,seq,limit+1);
    }
    public long markRead(UUID room,UUID user,long seq) {
        jdbc.update("UPDATE chat.chat_members SET last_read_seq=GREATEST(last_read_seq,?) WHERE room_id=? AND user_id=?",seq,room,user);return readSeq(room,user);
    }
}
