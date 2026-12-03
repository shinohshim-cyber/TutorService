package com.tutorservice.aichat.service;
import com.tutorservice.aichat.dto.AiDtos.*;
import com.tutorservice.aichat.dto.JobDtos.*;
import com.tutorservice.aichat.entity.AiJob;
import com.tutorservice.aichat.repository.*;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.*;
import com.tutorservice.identity.service.MemberService;
import java.time.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import org.springframework.stereotype.Service;
import org.springframework.transaction.*;
import org.springframework.transaction.support.*;
import com.tutorservice.memory.service.LongMemoryService;
import com.tutorservice.memory.repository.LongMemoryRepository;
import com.tutorservice.rag.service.RagService;
@Service
public class AiJobsService {
    private final AiJobRepository r;private final AiRepository originals;private final AuthVerifier auth;private final RefreshStore rate;private final AiJobEvents events;private final TransactionTemplate tx;
    private final CheckpointPin checkpoints;private final AiGateway gateway;
    private final LongMemoryService memories;private final LongMemoryRepository memoryRepository;
    private final RagService rag;
    public AiJobsService(AiJobRepository r,AiRepository originals,AuthVerifier auth,RefreshStore rate,AiJobEvents events,PlatformTransactionManager manager,CheckpointPin checkpoints,AiGateway gateway,LongMemoryService memories,LongMemoryRepository memoryRepository,RagService rag) { this.r=r;this.originals=originals;this.auth=auth;this.rate=rate;this.events=events;this.checkpoints=checkpoints;this.gateway=gateway;this.memories=memories;this.memoryRepository=memoryRepository;this.rag=rag;tx=new TransactionTemplate(manager); }
    public static JobView view(AiJob j) { return new JobView(j.id(),j.sessionId(),j.seq(),j.status(),j.attempt(),j.fence(),j.generation(),j.answerId(),j.error()); }
    private static ApiException conflict() { return new ApiException(409,"JOB_CONFLICT","작업의 현재 상태를 확인해 주세요."); }
    private void student(AuthPrincipal a) { originals.student(a,true);auth.current(a);r.lockControl(a.userId()); }
    public Registered enqueue(AuthPrincipal a,UUID session,Send input) {
        String body=AiService.question(input.body()),hash=MemberService.sha256(body);
        return tx.execute(t->{student(a);var s=r.lockSession(session);if(!a.userId().equals(s.get("student_id"))||!r.visible(a.userId(),session)) throw ApiException.missing();
            rate.rate("ai-enqueue",a.userId().toString(),20,60);
            var old=originals.attempt(session,input.clientMessageId());
            if(old.isPresent()) { if(!hash.equals(old.get().hash())) throw conflict();AiJob j=r.get(old.get().id(),true);return new Registered(j.id(),originals.turnMessages(j.id()).getFirst().id(),j.status()); }
            ContextLimits.question(body);
            if(!"OPEN".equals(s.get("status"))) throw conflict();
            if(r.pendingCount(a.userId())>=20) throw new ApiException(429,"JOB_LIMIT","대기 중인 상담이 많습니다.");
            if(ContextLimits.correction(body)){r.resetContext(session,s);s=r.lockSession(session);}
            checkpoints.pin(session);return r.enqueue(session,input.clientMessageId(),hash,body,s);
        });
    }
    public JobView get(AuthPrincipal a,UUID id) { originals.student(a,false);auth.current(a);var j=r.get(id,false);if(!r.visible(a.userId(),j.sessionId())) throw ApiException.missing();return view(j); }
    public List<JobView> list(AuthPrincipal a,UUID session) { originals.student(a,false);auth.current(a);if(!r.visible(a.userId(),session)) throw ApiException.missing();return r.list(session).stream().map(AiJobsService::view).toList(); }
    private record Locked(AiJob job,Map<String,Object> session,boolean active) {}
    private Locked lock(UUID id) { var before=r.get(id,false);UUID user=r.owner(before.sessionId());boolean active=r.lockUser(user);r.lockControl(user);var s=r.lockSession(before.sessionId());return new Locked(r.get(id,true),s,active); }
    private void allowed(Locked l) { if(!l.active()||!Set.of("OPEN","CLOSED").contains(l.session().get("status"))||((Number)l.session().get("generation")).longValue()!=l.job().generation()||(Set.of("RUNNING","SUCCEEDED").contains(l.job().status())&&!r.currentEpoch(l.job().id()))) throw conflict(); }
    private void running(Locked l,Execution e) {
        allowed(l);var j=l.job();if(!j.status().equals("RUNNING")||j.attempt()!=e.attempt()||j.fence()!=e.fence()||j.generation()!=e.generation()||!e.workerId().equals(j.workerId())||!j.id().equals(l.session().get("active_job"))||((Number)l.session().get("fence")).longValue()!=j.fence()||j.leaseUntil()==null||!j.leaseUntil().isAfter(r.now())||!j.deadline().isAfter(r.now())) throw conflict();
    }
    public Claimed claim(UUID id,Claim request) {
        return tx.execute(t->{var l=lock(id);var j=l.job();if(j.terminal()||!l.active()||!Set.of("OPEN","CLOSED").contains(l.session().get("status"))) return null;allowed(l);
            if(!Set.of("QUEUED","RETRY_WAIT").contains(j.status())||j.availableAt().isAfter(r.now())||!j.deadline().isAfter(r.now())||l.session().get("active_job")!=null) throw conflict();
            if(r.hasEarlier(j)) throw conflict();
            var current=r.start(j,l.session(),request.workerId());String question=originals.turnMessages(id).stream().filter(m->m.role().equals("USER")).findFirst().orElseThrow().body();
            return new Claimed(id,j.generation(),current.attempt(),current.fence(),current.leaseUntil().toString(),new Input(j.sessionId(),(UUID)l.session().get("thread_id"),id,current.fence(),List.of(),question));
        });
    }
    public void heartbeat(UUID id,Execution e) { tx.executeWithoutResult(t->{var l=lock(id);running(l,e);r.heartbeat(id);}); }
    public JobView result(UUID id,Result input) {
        String answer=AiService.answer(input.body()),hash=MemberService.sha256(answer);if(!hash.equals(input.resultHash())) throw conflict();
        return tx.execute(t->{var l=lock(id);allowed(l);var j=l.job();
            if(j.status().equals("SUCCEEDED")) { if(j.fence()!=input.fence()||j.attempt()!=input.attempt()||j.generation()!=input.generation()||!input.workerId().equals(j.workerId())||!hash.equals(j.resultHash())) throw conflict();return view(j); }
            running(l,new Execution(input.workerId(),input.generation(),input.attempt(),input.fence()));
            rag.validateCitations(id,j.attempt(),j.fence(),answer);r.acceptCheckpoint(j,input.checkpointId(),hash);r.complete(j,l.session(),answer,hash);return view(r.get(id,false));
        });
    }
    public void failure(UUID id,Failure input) { tx.executeWithoutResult(t->{var l=lock(id);running(l,new Execution(input.workerId(),input.generation(),input.attempt(),input.fence()));if(input.errorCode().equals("CONTEXT_LIMIT"))r.terminal(l.job(),"FAILED",input.errorCode());else retry(l.job(),input.errorCode());}); }
    private void retry(AiJob j,String error) {
        if(j.attempt()>=3||!j.deadline().isAfter(r.now())) {r.terminal(j,"FAILED",error);return;}
        long delay=Math.min(30,1L<<j.attempt());r.retry(j,error,delay*1000+java.util.concurrent.ThreadLocalRandom.current().nextInt(500));
    }
    public JobView cancel(AuthPrincipal a,UUID id) { return tx.execute(t->{student(a);var l=lock(id);if(!a.userId().equals(l.session().get("student_id"))||!r.visible(a.userId(),l.job().sessionId())) throw ApiException.missing();if(!l.job().terminal()) r.terminal(l.job(),"CANCELLED","USER_CANCELLED");return view(r.get(id,false));}); }
    public Map<String,Object> delete(AuthPrincipal a,UUID session) { return tx.execute(t->{student(a);var s=r.lockSession(session);if(!a.userId().equals(s.get("student_id"))) throw ApiException.missing();markDeleted(session,s);return Map.of("deletionId",session,"status",s.get("status").equals("DELETED")?"DELETED":"DELETING");}); }
    private void markDeleted(UUID session,Map<String,Object> s) {
        if(Set.of("DELETING","DELETED").contains(s.get("status"))) return;
        r.markDeleting(session,s);
    }
    public void preview(UUID id,Preview p) {
        if(p.delta().getBytes(StandardCharsets.UTF_8).length>256||p.delta().chars().anyMatch(c->c<32&&c!='\n'&&c!='\t'||c==127)) throw ApiException.invalid();
        tx.executeWithoutResult(t->{var l=lock(id);running(l,new Execution(p.workerId(),p.generation(),p.attempt(),p.fence()));if(p.seq()<=l.job().previewSeq()) return;
            if(p.seq()!=l.job().previewSeq()+1) throw conflict();r.previewed(id,p.seq());
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization(){@Override public void afterCommit(){events.preview((UUID)l.session().get("student_id"),l.job(),p);}});
        });
    }
    public boolean previewAllowed(UUID user,UUID id,long attempt,long fence,long generation) { try {var j=r.get(id,false);return r.visible(user,j.sessionId())&&j.status().equals("RUNNING")&&j.attempt()==attempt&&j.fence()==fence&&j.generation()==generation&&j.leaseUntil()!=null&&j.leaseUntil().isAfter(r.now());} catch(Exception e){return false;} }
    public void recover() {
        for(UUID id:r.expired()) tx.executeWithoutResult(t->{var l=lock(id);var j=l.job();if(j.terminal()) return;if(!l.active()) {markDeleted(j.sessionId(),l.session());return;}if(!j.deadline().isAfter(r.now())) r.terminal(j,"FAILED","DEADLINE_EXCEEDED");else if(j.status().equals("RUNNING")&&j.leaseUntil()!=null&&!j.leaseUntil().isAfter(r.now())) retry(j,"LEASE_EXPIRED");});
        for(UUID id:r.inactive()) tx.executeWithoutResult(t->{UUID user=r.owner(id);r.lockUser(user);r.lockControl(user);var s=r.lockSession(id);markDeleted(id,s);});
        for(UUID id:r.pendingCleanup()) tx.executeWithoutResult(t->{UUID user=r.owner(id);r.lockUser(user);r.lockControl(user);var s=r.lockSession(id);if(s.get("status").equals("DELETING")) r.cleanupData(id);});
    }
    public Map<String,Object> metrics() {return r.metrics();}
    public Map<String,Object> resetContext(AuthPrincipal a,UUID session) {return tx.execute(t->{student(a);var s=r.lockSession(session);if(!a.userId().equals(s.get("student_id"))||!r.visible(a.userId(),session))throw ApiException.missing();r.resetContext(session,s);return Map.of("status","INVALIDATED");});}
    public Object memory(UUID id,Execution input,Result save) {
        var payload=tx.execute(t->{var l=lock(id);running(l,input);var data=new HashMap<String,Object>();data.put("workerId",input.workerId());data.put("generation",input.generation());data.put("attempt",input.attempt());data.put("fence",input.fence());
            data.put("question",originals.turnMessages(id).stream().filter(m->m.role().equals("USER")).findFirst().orElseThrow().body());
            UUID user=(UUID)l.session().get("student_id");var selected=memories.retrieve(user,(String)data.get("question"));memoryRepository.refs(id,l.job().attempt(),l.job().fence(),selected);data.put("memories",selected);data.put("memoryEpoch",memoryRepository.control(user));
            if(save!=null){String answer=AiService.answer(save.body());if(!MemberService.sha256(answer).equals(save.resultHash()))throw conflict();data.put("answer",answer);}return data;});
        UUID user=r.owner(r.get(id,false).sessionId());
        var prepared=save==null?rag.prepare(user,(String)payload.get("question"),"HYBRID"):null;
        tx.executeWithoutResult(t->{var l=lock(id);running(l,input);payload.put("rag",rag.forJob(user,id,input.attempt(),input.fence(),prepared,save!=null));payload.put("graph",rag.graphForJob(id,input.attempt(),input.fence(),save!=null));});
        // FastAPI rechecks under the same row-lock order; never hold a lock across HTTP.
        Object result=gateway.memory(id,save!=null,payload);
        if(save==null)tx.executeWithoutResult(t->{var l=lock(id);running(l,input);rag.presented(id,input.attempt(),input.fence(),result);});
        return result;
    }
}
