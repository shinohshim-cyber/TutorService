package com.tutorservice.chat.entity;
import java.time.Instant;
import java.util.UUID;
public record ChatRoom(UUID id,UUID relationId,UUID teacherId,UUID studentId,long nextSeq,Instant createdAt) {}
