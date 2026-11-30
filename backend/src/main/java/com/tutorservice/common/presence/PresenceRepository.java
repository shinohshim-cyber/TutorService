package com.tutorservice.common.presence;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
@Repository
public class PresenceRepository {
    private final JdbcTemplate jdbc;
    public PresenceRepository(JdbcTemplate jdbc) { this.jdbc=jdbc; }
    public boolean allowed(UUID actor,UUID target) {
        if(actor.equals(target)) return true;
        return Boolean.TRUE.equals(jdbc.queryForObject("SELECT EXISTS(SELECT 1 FROM identity.teacher_student_relations r JOIN identity.users t ON t.id=r.teacher_id JOIN identity.users s ON s.id=r.student_id WHERE r.status='ACTIVE' AND t.status='ACTIVE' AND s.status='ACTIVE' AND ((r.teacher_id=? AND r.student_id=?) OR (r.student_id=? AND r.teacher_id=?)))",Boolean.class,actor,target,actor,target));
    }
}
