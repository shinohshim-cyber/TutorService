package com.tutorservice.aichat.service;
import com.tutorservice.aichat.dto.JobDtos.Preview;
import com.tutorservice.aichat.entity.AiJob;
import java.util.*;
import java.time.Instant;
import org.springframework.messaging.simp.*;
import org.springframework.stereotype.Component;
@Component
public class AiJobEvents {
    private final SimpMessagingTemplate socket;
    public AiJobEvents(SimpMessagingTemplate socket) { this.socket=socket; }
    public void send(UUID user,UUID session,String type,Object payload,AiJob preview) {
        send(user,session,type,payload,preview,UUID.randomUUID());
    }
    public void send(UUID user,UUID session,String type,Object payload,AiJob preview,UUID eventId) {
        var h=SimpMessageHeaderAccessor.create(SimpMessageType.MESSAGE);h.setHeader("tutorAiSessionId",session.toString());
        if(preview!=null) {h.setHeader("tutorAiJobId",preview.id().toString());h.setHeader("tutorAiAttempt",preview.attempt());h.setHeader("tutorAiFence",preview.fence());h.setHeader("tutorAiGeneration",preview.generation());}
        h.setLeaveMutable(true);socket.convertAndSendToUser(user.toString(),"/queue/events",Map.of("eventId",eventId,"type",type,"resourceId",session,"occurredAt",Instant.now().toString(),"version",1,"payload",payload),h.getMessageHeaders());
    }
    public void preview(UUID user,AiJob job,Preview p) {
        try {send(user,job.sessionId(),"AI_PREVIEW",Map.of("jobId",job.id(),"attempt",p.attempt(),"fence",p.fence(),"generation",p.generation(),"seq",p.seq(),"delta",p.delta(),"provisional",true),job);}
        catch(org.springframework.messaging.MessagingException ignored) { /* Preview loss is recovered from final DB state. */ }
    }
}
