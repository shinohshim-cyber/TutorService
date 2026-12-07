package com.tutorservice.chat.dto;
import com.tutorservice.chat.entity.*;
import jakarta.validation.constraints.*;
import java.util.UUID;
import java.util.List;
public final class ChatDtos {
    private ChatDtos() {}
    public record CreateRoom(@NotNull UUID relationId) {}
    public record Send(@NotNull UUID clientMessageId,@NotBlank @Size(max=8000) String body,UUID replyToId) {}
    public record Read(@Min(0) long lastReadSeq) {}
    public record RoomView(UUID id,UUID relationId,UUID teacherId,UUID studentId,String partnerName,long lastSeq,long lastReadSeq,long peerReadSeq,long unreadCount,MessageView lastMessage) {}
    public record Created(RoomView room,boolean created) {}
    public record ReadView(UUID roomId,UUID userId,long lastReadSeq) {}
    public record MessagePage(List<MessageView> items,String nextCursor,boolean hasMore,String beforeCursor,String afterCursor) {}
}
