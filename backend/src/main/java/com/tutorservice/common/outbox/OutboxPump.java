package com.tutorservice.common.outbox;

import com.tutorservice.chat.repository.ChatRepository;
import com.tutorservice.chat.service.ChatService;
import java.util.*;
import org.springframework.data.redis.connection.stream.*;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.messaging.simp.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxPump {
    public static final String STREAM="tutor:chat:events",GROUP="chat-v1",CONSUMER="spring-single";
    private final OutboxRepository repo;private final StringRedisTemplate redis;private final ChatRepository messages;private final ChatService chat;private final SimpMessagingTemplate socket;
    private boolean groupReady;
    public OutboxPump(OutboxRepository repo,StringRedisTemplate redis,ChatRepository messages,ChatService chat,SimpMessagingTemplate socket) { this.repo=repo;this.redis=redis;this.messages=messages;this.chat=chat;this.socket=socket; }
    @Scheduled(fixedDelay=50,initialDelay=1000) public void publish() {
        List<OutboxRepository.Event> batch;
        try {batch=repo.claim(50);} catch(Exception ignored) {return;}
        if(batch.isEmpty()) return;var published=new HashSet<UUID>();
        try {for(var e:batch) {var id=redis.opsForStream().add(STREAM,Map.of("eventId",e.id().toString()));if(id==null) break;published.add(e.id());}}
        catch(Exception ignored) { /* Partial XADD is settled below; uncertain writes may be delivered again. */ }
        try {repo.finish(batch,published);} catch(Exception ignored) { /* The durable claim lease recovers failed settlement. */ }
    }
    @Scheduled(fixedDelay=50,initialDelay=1500) public void consume() {
        try {
            if(!groupReady) {
                try {
                    if(!Boolean.TRUE.equals(redis.hasKey(STREAM))) redis.opsForStream().add(STREAM,Map.of("bootstrap","1"));
                    redis.opsForStream().createGroup(STREAM,ReadOffset.from("0"),GROUP);
                } catch(Exception e) { boolean exists=false;for(Throwable cause=e;cause!=null;cause=cause.getCause()) if(String.valueOf(cause.getMessage()).contains("BUSYGROUP")) exists=true;if(!exists) throw e; }
                groupReady=true;
            }
            var pending=redis.opsForStream().read(Consumer.from(GROUP,CONSUMER),StreamReadOptions.empty().count(50),StreamOffset.create(STREAM,ReadOffset.from("0")));
            if(pending!=null) handle(pending);
            var next=redis.opsForStream().read(Consumer.from(GROUP,CONSUMER),StreamReadOptions.empty().count(50),StreamOffset.create(STREAM,ReadOffset.lastConsumed()));
            if(next!=null) handle(next);
        } catch(Exception ignored) { groupReady=false; }
    }
    private void handle(List<MapRecord<String,Object,Object>> records) {
        if(records.isEmpty()) return;
        var ids=records.stream().map(r->r.getValue().get("eventId")).filter(Objects::nonNull).map(v->UUID.fromString(v.toString())).toList();
        repo.consume(ids,this::deliver);
        var streamIds=records.stream().map(MapRecord::getId).toArray(RecordId[]::new);
        redis.opsForStream().acknowledge(STREAM,GROUP,streamIds);
        redis.opsForStream().delete(STREAM,streamIds);
    }
    private void deliver(OutboxRepository.Event e) {
        var room=messages.room(e.roomId(),false);Object payload;
        if(e.messageId()!=null) payload=com.tutorservice.chat.dto.MessageView.of(messages.message(e.roomId(),e.messageId()).orElseThrow());
        else payload=Map.of("roomId",e.roomId(),"userId",e.actorId(),"lastReadSeq",e.seq());
        var event=Map.of("eventId",e.id(),"type",e.type(),"resourceId",e.roomId(),"occurredAt",e.createdAt(),"version",1,"payload",payload);
        for(UUID user:List.of(room.teacherId(),room.studentId())) if(chat.canAccess(user,e.roomId())) {
            var h=SimpMessageHeaderAccessor.create(SimpMessageType.MESSAGE);h.setHeader("tutorRoomId",e.roomId().toString());h.setLeaveMutable(true);
            socket.convertAndSendToUser(user.toString(),"/queue/events",event,h.getMessageHeaders());
        }
    }
}
