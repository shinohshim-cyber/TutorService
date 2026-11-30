package com.tutorservice.common.outbox;

import java.time.Instant;
import java.util.*;
import java.util.function.Consumer;
import org.springframework.jdbc.core.*;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Repository
public class OutboxRepository {
    private final JdbcTemplate jdbc;private final TransactionTemplate tx;
    public record Event(UUID id,UUID roomId,UUID messageId,UUID actorId,long seq,String type,Instant createdAt,UUID lease) {}
    private static final RowMapper<Event> EVENT=(r,n)->new Event(r.getObject("id",UUID.class),r.getObject("room_id",UUID.class),r.getObject("message_id",UUID.class),r.getObject("actor_id",UUID.class),r.getLong("room_seq"),r.getString("type"),r.getTimestamp("created_at").toInstant(),r.getObject("lease_token",UUID.class));
    public OutboxRepository(JdbcTemplate jdbc,PlatformTransactionManager manager) { this.jdbc=jdbc;tx=new TransactionTemplate(manager); }
    public Event claim() {
        return tx.execute(status->{
            var rows=jdbc.query("SELECT * FROM common.outbox_events WHERE (status='PENDING' AND available_at<=now()) OR (status='PUBLISHING' AND lease_until<now()) OR (status='SENT' AND published_at<now()-interval '60 seconds') ORDER BY created_at,id LIMIT 1 FOR UPDATE SKIP LOCKED",EVENT);
            if(rows.isEmpty()) return null;var e=rows.getFirst();UUID lease=UUID.randomUUID();
            jdbc.update("UPDATE common.outbox_events SET status='PUBLISHING',lease_token=?,lease_until=now()+interval '30 seconds',attempts=attempts+1 WHERE id=?",lease,e.id());
            return new Event(e.id(),e.roomId(),e.messageId(),e.actorId(),e.seq(),e.type(),e.createdAt(),lease);
        });
    }
    public void sent(Event e) { jdbc.update("UPDATE common.outbox_events SET status='SENT',published_at=now(),lease_until=NULL WHERE id=? AND lease_token=? AND status='PUBLISHING'",e.id(),e.lease()); }
    public void retry(Event e) { jdbc.update("UPDATE common.outbox_events SET status='PENDING',available_at=now()+interval '2 seconds',lease_until=NULL WHERE id=? AND lease_token=? AND status='PUBLISHING'",e.id(),e.lease()); }
    public void consume(UUID id,Consumer<Event> deliver) {
        tx.executeWithoutResult(status->{
            var rows=jdbc.query("SELECT * FROM common.outbox_events WHERE id=? FOR UPDATE",EVENT,id);if(rows.isEmpty()) return;var e=rows.getFirst();
            boolean done=Boolean.TRUE.equals(jdbc.queryForObject("SELECT EXISTS(SELECT 1 FROM common.processed_events WHERE consumer='chat-v1' AND event_id=?)",Boolean.class,id));
            if(!done) { deliver.accept(e);jdbc.update("INSERT INTO common.processed_events(consumer,event_id) VALUES ('chat-v1',?) ON CONFLICT DO NOTHING",id); }
            jdbc.update("UPDATE common.outbox_events SET status='DELIVERED',lease_until=NULL WHERE id=?",id);
        });
    }
}
