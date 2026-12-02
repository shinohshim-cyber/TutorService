package com.tutorservice.aichat.entity;
import java.time.Instant;
import java.util.UUID;
public record AiJob(UUID id,UUID sessionId,long seq,long generation,String status,int attempt,long fence,UUID workerId,Instant leaseUntil,Instant availableAt,Instant deadline,UUID answerId,String resultHash,String error,long previewSeq) {
    public boolean terminal() { return java.util.Set.of("SUCCEEDED","FAILED","CANCELLED").contains(status); }
}
