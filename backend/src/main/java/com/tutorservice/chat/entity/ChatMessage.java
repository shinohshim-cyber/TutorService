package com.tutorservice.chat.entity;
import java.time.Instant;
import java.util.UUID;
public record ChatMessage(UUID id,UUID roomId,long roomSeq,UUID senderId,UUID clientMessageId,String body,UUID replyToId,Instant createdAt) {}
