package com.tutorservice.aichat.service;

import com.tutorservice.aichat.dto.AiDtos.*;
import com.tutorservice.aichat.repository.AiRepository;
import com.tutorservice.aichat.entity.*;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.*;
import com.tutorservice.identity.service.MemberService;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class AiService {
    private final AiRepository repo;private final AuthVerifier auth;private final RefreshStore rate;private final AiGateway model;private final TransactionTemplate tx;
    public AiService(AiRepository repo,AuthVerifier auth,RefreshStore rate,AiGateway model,PlatformTransactionManager manager) { this.repo=repo;this.auth=auth;this.rate=rate;this.model=model;tx=new TransactionTemplate(manager); }
    private static Session view(AiSession s) { return new Session(s.id(),s.threadId(),s.title(),s.status(),s.createdAt()); }
    private void student(AuthPrincipal a,boolean lock) { repo.student(a,lock);auth.current(a); }
    public Session create(AuthPrincipal a,String title) { return tx.execute(s->{student(a,true);rate.rate("ai-session",a.userId().toString(),30,3600);return view(repo.create(a.userId(),title==null||title.isBlank()?"새 학습 상담":title.strip()));}); }
    public Session get(AuthPrincipal a,UUID id) { student(a,false);return view(repo.session(a.userId(),id,false)); }
    public PageResult<Session> list(AuthPrincipal a,String cursor,int limit) { student(a,false);PageResult.limit(limit);return PageResult.of(repo.sessions(a.userId(),PageResult.cursor(cursor),limit),limit,AiSession::id,AiService::view); }
    public Session close(AuthPrincipal a,UUID id) { return tx.execute(t->{student(a,true);repo.session(a.userId(),id,true);repo.close(id);return view(repo.session(a.userId(),id,false));}); }
    public record History(List<Message> items,String nextCursor,boolean hasMore) {}
    public History messages(AuthPrincipal a,UUID id,String cursor,int limit) {
        get(a,id);PageResult.limit(limit);long after=0;
        if(cursor!=null) try { if(cursor.length()>128) throw ApiException.invalid(); var parts=new String(Base64.getUrlDecoder().decode(cursor),StandardCharsets.UTF_8).split(":");if(parts.length!=2||!id.toString().equals(parts[0])) throw ApiException.invalid();after=Long.parseLong(parts[1]);if(after<0) throw ApiException.invalid(); } catch(IllegalArgumentException e) { throw ApiException.invalid(); }
        var rows=repo.messages(id,after,limit);boolean more=rows.size()>limit;var items=rows.stream().limit(limit).toList();String next=more?Base64.getUrlEncoder().withoutPadding().encodeToString((id+":"+items.getLast().messageSeq()).getBytes(StandardCharsets.UTF_8)):null;return new History(items,next,more);
    }
    public static String question(String text) { return bounded(text,2000); }
    public static String answer(String text) { return bounded(text,8000); }
    private static String bounded(String text,int limit) { if(text==null) throw ApiException.invalid();String v=text.replace("\r\n","\n").strip();if(v.isBlank()||v.getBytes(StandardCharsets.UTF_8).length>limit||v.chars().anyMatch(c->c<32&&c!='\n'&&c!='\t'||c==127)) throw ApiException.invalid();return v; }
    private static ApiException conflict() { return new ApiException(409,"AI_TURN_CONFLICT","처리 중인 상담 또는 전송 키를 확인해 주세요."); }
    private record Claim(Input input,Turn existing) {}
    public Turn send(AuthPrincipal a,UUID id,Send request) {
        String body=question(request.body());String hash=MemberService.sha256(body);
        Claim claim=tx.execute(t->{
            student(a,true);var s=repo.session(a.userId(),id,true);rate.rate("ai-turn",a.userId().toString(),20,60);
            var old=repo.attempt(id,request.clientMessageId());if(old.isPresent()&&!old.get().hash().equals(hash)) throw conflict();
            if(old.isPresent()&&old.get().status().equals("SUCCEEDED")) return new Claim(null,new Turn(old.get().id(),"SUCCEEDED",repo.turnMessages(old.get().id())));
            if(!s.status().equals("OPEN")||s.leased()) throw conflict();
            UUID turn=old.map(AiTurn::id).orElseGet(UUID::randomUUID);repo.start(s,turn,request.clientMessageId(),hash,body,old.isEmpty());
            return new Claim(new Input(id,s.threadId(),turn,s.fence()+1,repo.history(id),body),null);
        });
        if(claim.existing()!=null) return claim.existing();var input=claim.input();
        String answer;
        try { answer=model.generate(input); }
        catch(RuntimeException e) { tx.executeWithoutResult(t->{repo.student(a,true);var s=repo.session(a.userId(),id,true);if(input.turnId().equals(s.active())&&input.fence()==s.fence()) repo.fail(id,input.turnId(),input.fence());});throw ApiException.unavailable(); }
        return tx.execute(t->{
            student(a,true);var s=repo.session(a.userId(),id,true);
            if(!input.turnId().equals(s.active())||input.fence()!=s.fence()||!s.leased()) throw conflict();
            repo.complete(s,input.turnId(),input.fence(),answer);return new Turn(input.turnId(),"SUCCEEDED",repo.turnMessages(input.turnId()));
        });
    }
}
