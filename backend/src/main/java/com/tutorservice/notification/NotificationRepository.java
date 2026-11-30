package com.tutorservice.notification;
import com.tutorservice.common.web.ApiException;
import java.time.Instant;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
@Repository
public class NotificationRepository {
    private final JdbcTemplate jdbc;
    public NotificationRepository(JdbcTemplate jdbc) { this.jdbc=jdbc; }
    public record Notification(UUID id,UUID roomId,UUID messageId,String type,Instant readAt,Instant createdAt) {}
    public List<Notification> list(UUID user,UUID after,int limit) {
        return jdbc.query("SELECT n.* FROM common.notifications n JOIN chat.chat_rooms c ON c.id=n.room_id JOIN identity.teacher_student_relations r ON r.id=c.relation_id JOIN identity.users t ON t.id=c.teacher_id JOIN identity.users s ON s.id=c.student_id WHERE n.recipient_id=? AND n.id>? AND r.status='ACTIVE' AND t.status='ACTIVE' AND s.status='ACTIVE' ORDER BY n.id LIMIT ?",(r,n)->new Notification(r.getObject("id",UUID.class),r.getObject("room_id",UUID.class),r.getObject("message_id",UUID.class),r.getString("type"),r.getTimestamp("read_at")==null?null:r.getTimestamp("read_at").toInstant(),r.getTimestamp("created_at").toInstant()),user,after,limit+1);
    }
    public UUID room(UUID id,UUID user) { return jdbc.query("SELECT room_id FROM common.notifications WHERE id=? AND recipient_id=?",(r,n)->r.getObject(1,UUID.class),id,user).stream().findFirst().orElseThrow(ApiException::missing); }
    public void read(UUID id,UUID user) { jdbc.update("UPDATE common.notifications SET read_at=COALESCE(read_at,now()) WHERE id=? AND recipient_id=?",id,user); }
}
