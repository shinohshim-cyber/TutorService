package com.tutorservice.notification.dto;
import java.time.Instant;
import java.util.UUID;
public record NotificationView(UUID id,UUID roomId,UUID messageId,String type,Instant readAt,Instant createdAt) {}
