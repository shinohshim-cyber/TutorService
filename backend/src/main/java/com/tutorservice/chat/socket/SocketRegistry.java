package com.tutorservice.chat.socket;

import com.tutorservice.common.events.*;
import com.tutorservice.common.presence.PresenceService;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.AuthVerifier;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.*;
import org.springframework.web.socket.*;

@Component
public class SocketRegistry {
    private final Map<String,WebSocketSession> sessions=new ConcurrentHashMap<>();
    private final Map<String,SocketPrincipal> principals=new ConcurrentHashMap<>();
    private final Map<String,Long> touches=new ConcurrentHashMap<>();
    private final AuthVerifier verifier;private final PresenceService presence;
    public SocketRegistry(AuthVerifier verifier,PresenceService presence) { this.verifier=verifier;this.presence=presence; }
    public void opened(WebSocketSession session) { if(sessions.size()>=100) { try { session.close(CloseStatus.POLICY_VIOLATION); } catch(Exception ignored) {} return; }sessions.put(session.getId(),session); }
    public synchronized void register(String id,SocketPrincipal user) {
        if(!sessions.containsKey(id)||principals.values().stream().filter(p->p.auth().userId().equals(user.auth().userId())).count()>=5) throw new ApiException(429,"CONNECTION_LIMIT","연결 수를 줄여 주세요.");
        principals.put(id,user);touch(id);
    }
    public SocketPrincipal require(String id) { var p=principals.get(id);if(p==null) throw ApiException.unauthorized();valid(p);return p; }
    public void valid(SocketPrincipal p) { if(!p.expiresAt().isAfter(Instant.now())) throw ApiException.unauthorized();verifier.current(p.auth()); }
    public void touch(String id) { var p=principals.get(id);if(p!=null) { long now=System.currentTimeMillis();if(now-touches.getOrDefault(id,0L)>=20000) { presence.touch(p.auth().userId(),id);touches.put(id,now); } } }
    public void removed(String id) { sessions.remove(id);touches.remove(id);var p=principals.remove(id);if(p!=null) presence.remove(p.auth().userId(),id); }
    public void close(String id) { var session=sessions.get(id);removed(id);if(session!=null) try { session.close(CloseStatus.POLICY_VIOLATION); } catch(Exception ignored) {} }
    @Scheduled(fixedDelay=1000) public void validateAll() { principals.forEach((id,p)->{ try { valid(p); } catch(Exception e) { close(id); } }); }
    @TransactionalEventListener(phase=TransactionPhase.AFTER_COMMIT) public void usersRevoked(UsersRevoked event) { principals.forEach((id,p)->{if(event.userIds().contains(p.auth().userId())) close(id);}); }
    @EventListener public void familyRevoked(FamilyRevoked event) { principals.forEach((id,p)->{if(event.family().equals(p.auth().family())) close(id);}); }
}
