package com.tutorservice.aichat.service;
import com.tutorservice.aichat.repository.AiJobRepository;
import java.util.*;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
@Component
public class AiJobPump {
    private final AiJobRepository r;private final AiJobsService jobs;private final AiJobEvents events;private final StringRedisTemplate redis;private final TransactionTemplate tx;
    public AiJobPump(AiJobRepository r,AiJobsService jobs,AiJobEvents events,StringRedisTemplate redis,PlatformTransactionManager manager) {this.r=r;this.jobs=jobs;this.events=events;this.redis=redis;tx=new TransactionTemplate(manager);}
    @Scheduled(fixedDelay=1000,initialDelay=3000) public void recover() {try {jobs.recover();} catch(Exception ignored) {}}
    @Scheduled(fixedDelay=500,initialDelay=2000) public void publish() {
        for(int n=0;n<20;n++) {
            UUID lease=UUID.randomUUID();
            Map<String,Object> event=tx.execute(t->r.claimEvent(lease));
            if(event==null) break;
            try {
                UUID jobId=(UUID)event.get("turn_id");boolean request=event.get("type").equals("AI_TURN_REQUESTED");
                if(request) redis.opsForStream().add("tutor:ai:jobs",Map.of("eventId",event.get("id").toString(),"jobId",jobId.toString(),"schemaVersion","1"));
                else {var j=r.get(jobId,false);UUID owner=r.owner(j.sessionId());if(r.visible(owner,j.sessionId())) events.send(owner,j.sessionId(),"AI_FINAL",AiJobsService.view(j),null,(UUID)event.get("id"));}
                r.eventSent((UUID)event.get("id"),lease,request);
            } catch(Exception e) {r.eventRetry((UUID)event.get("id"),lease);break;}
        }
        try {for(var row:r.unpublishedDeadLetters()) {redis.opsForStream().add("tutor:ai:dlq",Map.of("jobId",row.get("job_id").toString(),"errorCode",row.get("error_code").toString()));r.deadLetterPublished((UUID)row.get("job_id"));}} catch(Exception ignored) {}
    }
}
