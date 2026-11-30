package com.tutorservice.chat.socket;
import com.tutorservice.chat.dto.ChatDtos.*;
import com.tutorservice.chat.service.ChatService;
import com.tutorservice.common.web.ApiException;
import jakarta.validation.Valid;
import java.util.*;
import org.springframework.messaging.handler.annotation.*;
import org.springframework.messaging.simp.annotation.SendToUser;
import org.springframework.stereotype.Controller;
@Controller
public class SocketController {
    private final ChatService chat;
    public SocketController(ChatService chat) { this.chat=chat; }
    @MessageMapping("/chat/rooms/{id}/messages") public void send(SocketPrincipal actor,@DestinationVariable("id") UUID id,@Valid @Payload Send input) { chat.send(actor.auth(),id,input); }
    @MessageMapping("/chat/rooms/{id}/read") public void read(SocketPrincipal actor,@DestinationVariable("id") UUID id,@Valid @Payload Read input) { chat.read(actor.auth(),id,input.lastReadSeq()); }
    @MessageExceptionHandler @SendToUser(value="/queue/errors",broadcast=false)
    public Map<String,String> error(Exception e) { return Map.of("code",e instanceof ApiException a?a.code:"INVALID_INPUT","traceId",UUID.randomUUID().toString()); }
}
