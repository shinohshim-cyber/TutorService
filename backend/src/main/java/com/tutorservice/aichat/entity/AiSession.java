package com.tutorservice.aichat.entity;
import java.util.UUID;
public record AiSession(UUID id,UUID threadId,String title,String status,String createdAt,long seq,long fence,UUID active,boolean leased) {}
