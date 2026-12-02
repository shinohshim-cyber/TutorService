package com.tutorservice.aichat.dto;
import jakarta.validation.constraints.*;
import java.util.*;
public final class JobDtos {
    private JobDtos() {}
    public record JobView(UUID jobId,UUID sessionId,long seq,String status,int attempt,long fence,long generation,UUID answerMessageId,String errorCode) {}
    public record Registered(UUID jobId,UUID messageId,String status) {}
    public record Claim(@NotNull UUID workerId) {}
    public record Execution(@NotNull UUID workerId,@Min(1) long generation,@Min(1) int attempt,@Min(1) long fence) {}
    public record Result(@NotNull UUID workerId,@Min(1) long generation,@Min(1) int attempt,@Min(1) long fence,@NotBlank String body,@Pattern(regexp="[0-9a-f]{64}") @NotNull String resultHash,String checkpointId) {}
    public record Preview(@NotNull UUID workerId,@Min(1) long generation,@Min(1) int attempt,@Min(1) long fence,@Min(1) long seq,@NotNull @Size(min=1) String delta) {}
    public record Failure(@NotNull UUID workerId,@Min(1) long generation,@Min(1) int attempt,@Min(1) long fence,@Pattern(regexp="MODEL_UNAVAILABLE|MODEL_TIMEOUT|INVALID_OUTPUT|CONTEXT_LIMIT") @NotNull String errorCode) {}
    public record Claimed(UUID jobId,long generation,int attempt,long fence,String leaseUntil,AiDtos.Input input) {}
}
