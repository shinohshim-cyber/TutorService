package com.tutorservice.chat.service;

import com.tutorservice.chat.dto.ChatDtos.*;
import com.tutorservice.chat.entity.*;
import com.tutorservice.chat.repository.ChatRepository;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.*;
import com.tutorservice.identity.service.MemberService;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ChatService {
    private final ChatRepository repo;private final AuthVerifier auth;private final RefreshStore rate;private final ChatCursor cursor;
    public ChatService(ChatRepository repo,AuthVerifier auth,RefreshStore rate,ChatCursor cursor) { this.repo=repo;this.auth=auth;this.rate=rate;this.cursor=cursor; }
    public void access(AuthPrincipal actor,UUID room) { auth.current(actor);if(!repo.accessible(room,actor.userId())) throw ApiException.missing(); }
    public boolean canAccess(UUID user,UUID room) { return repo.accessible(room,user); }
    private ChatRoom lock(AuthPrincipal actor,UUID id) {
        var r=repo.room(id,false);repo.lockUsers(actor,r.teacherId(),r.studentId());
        auth.current(actor);repo.relation(r.relationId(),true);return repo.room(id,true);
    }
    @Transactional public Created create(AuthPrincipal actor,UUID relation) {
        var r=repo.relation(relation,false);repo.lockUsers(actor,r.teacher(),r.student());auth.current(actor);r=repo.relation(relation,true);
        var existing=repo.byRelation(relation);var room=existing.orElseGet(()->repo.create(repo.relation(relation,false)));
        return new Created(repo.view(room,actor.userId()),existing.isEmpty());
    }
    public PageResult<RoomView> rooms(AuthPrincipal actor,String after,int limit) {
        auth.current(actor);return PageResult.of(repo.rooms(actor.userId(),PageResult.cursor(after),PageResult.limit(limit)),limit,ChatRoom::id,r->repo.view(r,actor.userId()));
    }
    public static String canonical(String body) {
        if(body==null) throw ApiException.invalid();String value=body.replace("\r\n","\n").strip();
        if(value.isBlank()||value.getBytes(StandardCharsets.UTF_8).length>8000||value.chars().anyMatch(c->(c<32&&c!='\n'&&c!='\t')||c==127)) throw ApiException.invalid();return value;
    }
    @Transactional public ChatMessage send(AuthPrincipal actor,UUID id,Send input) {
        var room=lock(actor,id);String body=canonical(input.body());if(input.clientMessageId()==null) throw ApiException.invalid();
        rate.rate("chat-send",actor.userId().toString(),60,60);
        String hash=MemberService.sha256(body+"\0"+(input.replyToId()==null?"":input.replyToId()));
        var old=repo.existing(id,actor.userId(),input.clientMessageId());
        if(old.isPresent()) { if(!hash.equals(repo.hash(old.get().id()))) throw new ApiException(409,"IDEMPOTENCY_CONFLICT","같은 전송 키로 다른 내용을 보낼 수 없습니다.");return old.get(); }
        if(input.replyToId()!=null&&repo.message(id,input.replyToId()).isEmpty()) throw ApiException.missing();
        return repo.insert(room,actor.userId(),input.clientMessageId(),body,input.replyToId(),hash);
    }
    public record MessagePage(List<com.tutorservice.chat.dto.MessageView> items,String nextCursor,boolean hasMore,String beforeCursor,String afterCursor) {}
    public MessagePage messages(AuthPrincipal actor,UUID room,String before,String after,int limit) {
        access(actor,room);PageResult.limit(limit);if(before!=null&&after!=null) throw ApiException.invalid();
        boolean forward=after!=null;long seq=forward?cursor.decode(room,after):before==null?Long.MAX_VALUE:cursor.decode(room,before);
        var rows=repo.messages(room,seq,forward,limit);boolean more=rows.size()>limit;var result=new ArrayList<>(rows.stream().limit(limit).toList());
        if(!forward) Collections.reverse(result);
        String first=result.isEmpty()?before:cursor.encode(room,result.getFirst().roomSeq());
        String last=result.isEmpty()?after:cursor.encode(room,result.getLast().roomSeq());
        return new MessagePage(result.stream().map(com.tutorservice.chat.dto.MessageView::of).toList(),more?(forward?last:first):null,more,first,last==null?cursor.encode(room,0):last);
    }
    @Transactional public ReadView read(AuthPrincipal actor,UUID id,long seq) {
        var room=lock(actor,id);if(seq<0||seq>=room.nextSeq()) throw ApiException.invalid();
        long previous=repo.readSeq(id,actor.userId());long read=repo.markRead(id,actor.userId(),seq);
        if(read>previous) repo.event(id,null,actor.userId(),read,"CHAT_READ");return new ReadView(id,actor.userId(),read);
    }
}
