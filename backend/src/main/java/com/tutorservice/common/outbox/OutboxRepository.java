package com.tutorservice.common.outbox;

import java.time.Instant;
import java.util.*;
import java.util.function.Consumer;
import org.springframework.jdbc.core.*;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Repository
public class OutboxRepository {
    private final JdbcTemplate jdbc;private final NamedParameterJdbcTemplate named;private final TransactionTemplate tx;
    public record Event(UUID id,UUID roomId,UUID messageId,UUID actorId,long seq,String type,Instant createdAt,UUID lease) {}
    private static final RowMapper<Event> EVENT=(r,n)->new Event(r.getObject("id",UUID.class),r.getObject("room_id",UUID.class),r.getObject("message_id",UUID.class),r.getObject("actor_id",UUID.class),r.getLong("room_seq"),r.getString("type"),r.getTimestamp("created_at").toInstant(),r.getObject("lease_token",UUID.class));
    public OutboxRepository(JdbcTemplate jdbc,PlatformTransactionManager manager) { this.jdbc=jdbc;named=new NamedParameterJdbcTemplate(jdbc);tx=new TransactionTemplate(manager); }
    public List<Event> claim(int limit) {
        if(limit<1||limit>50) throw new IllegalArgumentException("Invalid outbox batch size");
        return tx.execute(status->{
            var rows=jdbc.query("WITH candidates AS (SELECT id FROM common.outbox_events WHERE (status='PENDING' AND available_at<=now()) OR (status='PUBLISHING' AND lease_until<now()) OR (status='SENT' AND published_at<now()-interval '60 seconds') ORDER BY created_at,id LIMIT ? FOR UPDATE SKIP LOCKED) UPDATE common.outbox_events e SET status='PUBLISHING',lease_token=?,lease_until=now()+interval '30 seconds',attempts=e.attempts+1 FROM candidates c WHERE e.id=c.id RETURNING e.*",EVENT,limit,UUID.randomUUID());
            return rows.stream().sorted(Comparator.comparing(Event::createdAt).thenComparing(Event::id)).toList();
        });
    }
    public void finish(List<Event> claimed,Set<UUID> published) {
        if(claimed.isEmpty()) return;
        tx.executeWithoutResult(status->{
            var ids=claimed.stream().map(Event::id).toList();
            // The consumer locks these rows in the same order. Never regress DELIVERED or a newer lease.
            named.queryForList("SELECT id FROM common.outbox_events WHERE id IN (:ids) ORDER BY id FOR UPDATE",Map.of("ids",ids),UUID.class);
            for(var group:List.of(true,false)) {
                var selected=claimed.stream().filter(e->published.contains(e.id())==group).map(Event::id).toList();if(selected.isEmpty()) continue;
                named.update("UPDATE common.outbox_events SET "+(group?"status='SENT',published_at=clock_timestamp()":"status='PENDING',available_at=clock_timestamp()+interval '2 seconds'")+",lease_until=NULL WHERE id IN (:ids) AND lease_token=:lease AND status='PUBLISHING'",Map.of("ids",selected,"lease",claimed.getFirst().lease()));
            }
        });
    }
    public void consume(List<UUID> input,Consumer<Event> deliver) {
        if(input.isEmpty()) return;
        if(input.size()>50) throw new IllegalArgumentException("Invalid outbox batch size");
        tx.executeWithoutResult(status->{
            var ids=new LinkedHashSet<>(input);var parameters=Map.of("ids",ids);
            var rows=named.query("SELECT * FROM common.outbox_events WHERE id IN (:ids) ORDER BY id FOR UPDATE",parameters,EVENT);
            var byId=new HashMap<UUID,Event>();rows.forEach(e->byId.put(e.id(),e));
            var done=new HashSet<>(named.queryForList("SELECT event_id FROM common.processed_events WHERE consumer='chat-v1' AND event_id IN (:ids)",parameters,UUID.class));
            var processed=new ArrayList<Object[]>();
            for(UUID id:ids) {var e=byId.get(id);if(e!=null&&!done.contains(id)) {deliver.accept(e);processed.add(new Object[]{id});}}
            jdbc.batchUpdate("INSERT INTO common.processed_events(consumer,event_id) VALUES ('chat-v1',?) ON CONFLICT DO NOTHING",processed);
            named.update("UPDATE common.outbox_events SET status='DELIVERED',lease_until=NULL WHERE id IN (:ids)",parameters);
        });
    }
}
