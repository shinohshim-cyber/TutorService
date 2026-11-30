package com.tutorservice.chat.dto;
import com.tutorservice.chat.entity.ChatMessage;
import java.time.Instant;
import java.util.UUID;
public record MessageView(UUID id,UUID roomId,long roomSeq,UUID senderId,UUID clientMessageId,String body,UUID replyToId,Instant createdAt) {
    public static MessageView of(ChatMessage m) { return new MessageView(m.id(),m.roomId(),m.roomSeq(),m.senderId(),m.clientMessageId(),m.body(),m.replyToId(),m.createdAt()); }
}
