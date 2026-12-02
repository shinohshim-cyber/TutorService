package com.tutorservice.memory.service;

import com.tutorservice.aichat.repository.*;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.*;
import com.tutorservice.memory.dto.MemoryDtos.*;
import com.tutorservice.memory.repository.LongMemoryRepository;
import java.sql.Timestamp;
import java.time.*;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class LongMemoryService {
    private final LongMemoryRepository r;private final AiJobRepository jobs;private final AiRepository originals;private final AuthVerifier auth;private final TransactionTemplate tx;
    public LongMemoryService(LongMemoryRepository r,AiJobRepository jobs,AiRepository originals,AuthVerifier auth,PlatformTransactionManager manager){this.r=r;this.jobs=jobs;this.originals=originals;this.auth=auth;tx=new TransactionTemplate(manager);}
    private static ApiException conflict(){return new ApiException(409,"MEMORY_CONFLICT","기억이 변경되었습니다. 새로고침해 주세요.");}
    private long owner(AuthPrincipal a){originals.student(a,true);auth.current(a);return r.control(a.userId());}
    private Map<String,Object> view(Map<String,Object> m){var out=new LinkedHashMap<String,Object>();for(String key:List.of("id","type","value","status","revision","manual","confidence"))out.put(key,m.get(key));out.put("expiresAt",((Timestamp)m.get("expires_at")).toInstant().toString());out.put("updatedAt",((Timestamp)m.get("updated_at")).toInstant().toString());out.put("sources",r.sources((UUID)m.get("id")).stream().map(s->Map.of("sessionId",s.get("session_id"),"jobId",s.get("job_id"),"messageId",s.get("message_id"),"createdAt",((Timestamp)s.get("created_at")).toInstant().toString())).toList());return out;}
    public Object list(AuthPrincipal a,String cursor,int limit){return tx.execute(t->{owner(a);PageResult.limit(limit);var rows=r.list(a.userId(),cursor==null?null:PageResult.cursor(cursor),limit);return PageResult.of(rows,limit,m->(UUID)m.get("id"),this::view);});}
    private void suppress(UUID user,Map<String,Object> m,String reason){r.suppress(user,"FINGERPRINT",(String)m.get("fingerprint"),reason);for(var source:r.sources((UUID)m.get("id")))r.suppress(user,"SOURCE",source.get("message_id").toString(),reason);}
    private void changed(UUID user,UUID except){r.bump(user,except);jobs.invalidateStudentContext(user);}
    public Object edit(AuthPrincipal a,UUID id,Edit input){return tx.execute(t->{owner(a);var m=r.memory(a.userId(),id);if(!Set.of("ACTIVE","CONFLICT").contains(m.get("status"))||((Number)m.get("revision")).longValue()!=input.revision())throw conflict();String value=MemoryPolicy.value((String)m.get("type"),input.value());String hash=MemoryPolicy.fingerprint((String)m.get("type"),value);suppress(a.userId(),m,"CORRECTED");
        for(var other:r.slot(a.userId(),(String)m.get("type"),(String)m.get("slot")))if(!other.get("id").equals(id)){suppress(a.userId(),other,"CORRECTED");r.remove((UUID)other.get("id"),"DELETED");}
        String slot=MemoryPolicy.slot((String)m.get("type"),value);for(var other:r.slot(a.userId(),(String)m.get("type"),slot))if(!other.get("id").equals(id)){suppress(a.userId(),other,"CORRECTED");r.remove((UUID)other.get("id"),"DELETED");}
        r.manual(a.userId(),id,value,hash,slot,MemoryPolicy.days((String)m.get("type")));r.audit(a.userId(),id,"MANUAL_EDIT",input.revision()+1,hash);changed(a.userId(),null);return view(r.memory(a.userId(),id));});}
    public Object delete(AuthPrincipal a,UUID id,Delete input){return tx.execute(t->{owner(a);var m=r.memory(a.userId(),id);if(m.get("status").equals("DELETED"))return Map.of("status","DELETED");if(((Number)m.get("revision")).longValue()!=input.revision())throw conflict();suppress(a.userId(),m,"DELETED");r.remove(id,"DELETED");r.audit(a.userId(),id,"DELETED",input.revision()+1,(String)m.get("fingerprint"));changed(a.userId(),null);return Map.of("status","DELETED");});}
    public List<Map<String,Object>> retrieve(UUID user,String query){
        var rows=r.active(user);Instant now=r.now();
        rows.sort(Comparator.<Map<String,Object>>comparingDouble(m->score(m,query,now)).reversed().thenComparing(m->m.get("id").toString()));
        return rows.stream().filter(m->score(m,query,now)>=0.05).limit(3).map(m->Map.<String,Object>of("id",m.get("id"),"type",m.get("type"),"value",m.get("value"),"revision",m.get("revision"))).toList();
    }
    private static double score(Map<String,Object> m,String query,Instant now){double age=Duration.between(((Timestamp)m.get("last_evidence_at")).toInstant(),now).toSeconds()/86400.0;double relevance=Arrays.stream(query.split("\\s+")).filter(w->w.length()>1&&m.get("value").toString().contains(w)).findAny().isPresent()?2:1;return relevance*((Number)m.get("confidence")).doubleValue()*MemoryPolicy.decay(((Number)m.get("salience")).doubleValue(),age);}
    private record Locked(Map<String,Object> reservation,Map<String,Object> session,UUID user,long epoch,boolean active){}
    private Locked lock(UUID id){var first=r.reservation(id,false);UUID user=(UUID)first.get("student_id");boolean active=r.lockUser(user);long epoch=r.control(user);var session=r.session((UUID)first.get("session_id"));return new Locked(r.reservation(id,true),session,user,epoch,active);}
    private boolean allowed(Locked l){return l.active&&Set.of("OPEN","CLOSED").contains(l.session.get("status"))&&l.reservation.get("generation").equals(l.session.get("generation"))&&r.validEvent((UUID)l.reservation.get("id"));}
    private void running(Locked l,Execution e){var x=l.reservation;if(!allowed(l)||!x.get("status").equals("RUNNING")||!e.workerId().equals(x.get("worker_id"))||e.attempt()!=((Number)x.get("attempt")).intValue()||e.fence()!=((Number)x.get("fence")).longValue()||e.epoch()!=l.epoch||e.epoch()!=((Number)x.get("epoch")).longValue()||x.get("lease_until")==null||!((Timestamp)x.get("lease_until")).toInstant().isAfter(r.now())||!((Timestamp)x.get("deadline_at")).toInstant().isAfter(r.now()))throw conflict();}
    public Object claim(Claim input){
        for(UUID id:r.claimable()){
            var result=tx.execute(t->{var l=lock(id);var x=l.reservation;if(!allowed(l)){r.invalidate(id,"SOURCE_INVALID");return null;}if(!Set.of("RESERVED","RETRY_WAIT").contains(x.get("status"))||((Timestamp)x.get("available_at")).toInstant().isAfter(r.now()))return null;if(!((Timestamp)x.get("deadline_at")).toInstant().isAfter(r.now())){r.retry(x);return null;}
                var sources=r.sourceBatch(x);long to=sources.isEmpty()?((Number)x.get("source_to")).longValue():((Number)sources.getLast().get("seq")).longValue();r.start(id,input.workerId(),l.epoch,to,r.more(x,to));var fresh=r.reservation(id,false);
                return Map.of("id",id,"attempt",fresh.get("attempt"),"fence",fresh.get("fence"),"epoch",l.epoch,"sources",sources.stream().map(s->Map.of("sourceId",s.get("id"),"body",MemoryPolicy.safe((String)s.get("body"))?s.get("body"):"" )).toList());});
            if(result!=null)return result;
        }return null;
    }
    public void stage(UUID id,Stage input){tx.executeWithoutResult(t->{var l=lock(id);running(l,new Execution(input.workerId(),input.attempt(),input.fence(),input.epoch()));for(var c:input.candidates()){
        var source=r.source(l.reservation,c.sourceId());String value=MemoryPolicy.value(c.type(),c.value());if(!MemoryPolicy.safe((String)source.get("body"))||!source.get("body").toString().contains(value)||!MemoryPolicy.explicit(c.type(),value))throw ApiException.invalid();String hash=MemoryPolicy.fingerprint(c.type(),value);if(((Timestamp)source.get("source_at")).toInstant().plus(Duration.ofDays(MemoryPolicy.days(c.type()))).isAfter(r.now())&&!r.suppressed(l.user,c.sourceId(),hash))r.stage(id,l.user,input.fence(),c.sourceId(),c.type(),value,hash);
    }});}
    public Object finish(UUID id,Execution input){return tx.execute(t->{var l=lock(id);var x=l.reservation;if(x.get("status").equals("SUCCEEDED")&&input.workerId().equals(x.get("worker_id"))&&input.attempt()==((Number)x.get("attempt")).intValue()&&input.fence()==((Number)x.get("fence")).longValue()&&input.epoch()==((Number)x.get("epoch")).longValue())return Map.of("status","SUCCEEDED");running(l,input);boolean changed=false;int published=0;
        for(var c:r.staged(id,input.fence())){
            UUID sourceId=(UUID)c.get("message_id");var source=r.source(x,sourceId);String type=(String)c.get("type"),value=(String)c.get("value"),hash=(String)c.get("fingerprint");if(!MemoryPolicy.safe((String)source.get("body"))||!source.get("body").toString().contains(value)||r.suppressed(l.user,sourceId,hash))continue;
            Timestamp evidence=(Timestamp)source.get("source_at");if(!evidence.toInstant().plus(Duration.ofDays(MemoryPolicy.days(type))).isAfter(r.now()))continue;
            String slot=MemoryPolicy.slot(type,value);var existing=r.slot(l.user,type,slot);var same=existing.stream().filter(m->hash.equals(m.get("fingerprint"))).findFirst();UUID memory;
            if(same.isPresent())memory=(UUID)same.get().get("id");
            else{
                if(existing.stream().anyMatch(m->Boolean.TRUE.equals(m.get("manual"))&&m.get("status").equals("ACTIVE")))continue;
                if(r.count(l.user)>=200)continue;
                for(var old:existing)if(old.get("status").equals("ACTIVE")){r.conflict(l.user,(UUID)old.get("id"));changed=true;}
                memory=UUID.randomUUID();r.add(memory,l.user,type,slot,value,hash,existing.isEmpty()?"ACTIVE":"CONFLICT",MemoryPolicy.confidence(type),MemoryPolicy.days(type),evidence);
            }
            if(r.addSource(memory,source))r.evidence(memory,MemoryPolicy.days(type),evidence);published++;
        }
        if(changed)changed(l.user,id);r.finish(x);return Map.of("status",(Boolean)x.get("has_more")?"RESERVED":"SUCCEEDED","published",published);});}
    public void recover(){
        for(UUID id:r.expiredJobs())tx.executeWithoutResult(t->{var l=lock(id);var x=l.reservation;if(!allowed(l))r.invalidate(id,"SOURCE_INVALID");else if(Set.of("RESERVED","RUNNING","RETRY_WAIT").contains(x.get("status"))&&(!((Timestamp)x.get("deadline_at")).toInstant().isAfter(r.now())||(x.get("status").equals("RUNNING")&&x.get("lease_until")!=null&&!((Timestamp)x.get("lease_until")).toInstant().isAfter(r.now()))))r.retry(x);});
        for(UUID user:r.cleanupUsers())tx.executeWithoutResult(t->{boolean active=r.lockUser(user);r.control(user);boolean removed=false;if(!active){r.purgeUser(user);removed=true;}else for(var m:r.owned(user)){
            UUID id=(UUID)m.get("id");if(!((Timestamp)m.get("expires_at")).toInstant().isAfter(r.now())){r.remove(id,"EXPIRED");removed=true;continue;}
            if(!Boolean.TRUE.equals(m.get("manual"))&&!r.hasSource(id)){r.remove(id,"INACTIVE");removed=true;}
        }if(removed)changed(user,null);});
    }
}
