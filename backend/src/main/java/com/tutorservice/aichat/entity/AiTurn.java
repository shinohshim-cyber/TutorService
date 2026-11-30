package com.tutorservice.aichat.entity;
import java.util.UUID;
public record AiTurn(UUID id,String hash,String status,long fence) {}
