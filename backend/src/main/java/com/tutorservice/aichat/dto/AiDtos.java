package com.tutorservice.aichat.dto;

import jakarta.validation.constraints.*;
import java.util.*;

public final class AiDtos {
    private AiDtos() {}
    public record Create(@Size(max=80) String title) {}
    public record Send(@NotNull UUID clientMessageId,@NotBlank String body) {}
    public record Session(UUID id,UUID threadId,String title,String status,String createdAt) {}
    public record Message(UUID id,long messageSeq,String role,String body,UUID clientMessageId,String turnStatus,String createdAt,UUID turnId) {}
    public record Turn(UUID turnId,String status,List<Message> messages) {}
    public record History(List<Message> items,String nextCursor,boolean hasMore) {}
    public record Context(String role,String content) {}
    public record Input(UUID sessionId,UUID threadId,UUID turnId,long fence,List<Context> history,String question) {}
}
