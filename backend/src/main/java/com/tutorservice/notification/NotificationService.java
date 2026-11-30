package com.tutorservice.notification;
import com.tutorservice.chat.service.ChatService;
import com.tutorservice.common.web.PageResult;
import com.tutorservice.identity.security.*;
import com.tutorservice.notification.dto.NotificationView;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;
@Service
public class NotificationService {
    private final NotificationRepository repo;private final ChatService chat;private final AuthVerifier verifier;
    public NotificationService(NotificationRepository repo,ChatService chat,AuthVerifier verifier) { this.repo=repo;this.chat=chat;this.verifier=verifier; }
    public PageResult<NotificationView> list(AuthPrincipal auth,String cursor,int limit) {
        verifier.current(auth);return PageResult.of(repo.list(auth.userId(),PageResult.cursor(cursor),PageResult.limit(limit)),limit,NotificationRepository.Notification::id,n->new NotificationView(n.id(),n.roomId(),n.messageId(),n.type(),n.readAt(),n.createdAt()));
    }
    @Transactional public void read(AuthPrincipal auth,UUID id) { chat.access(auth,repo.room(id,auth.userId()));repo.read(id,auth.userId()); }
}
