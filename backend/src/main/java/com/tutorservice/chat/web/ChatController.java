package com.tutorservice.chat.web;
import com.tutorservice.chat.dto.ChatDtos.*;
import com.tutorservice.chat.dto.MessageView;
import com.tutorservice.chat.service.ChatService;
import com.tutorservice.common.web.PageResult;
import com.tutorservice.identity.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/v1/chat/rooms")
public class ChatController {
    private final ChatService service;
    public ChatController(ChatService service) { this.service=service; }
    @PostMapping public ResponseEntity<RoomView> create(@AuthenticationPrincipal AuthPrincipal auth,@Valid @RequestBody CreateRoom input) { var r=service.create(auth,input.relationId());return ResponseEntity.status(r.created()?201:200).body(r.room()); }
    @GetMapping public PageResult<RoomView> rooms(@AuthenticationPrincipal AuthPrincipal auth,@RequestParam(name="cursor",required=false) String cursor,@RequestParam(name="limit",defaultValue="30") int limit) { return service.rooms(auth,cursor,limit); }
    @PostMapping("/{id}/messages") public MessageView send(@AuthenticationPrincipal AuthPrincipal auth,@PathVariable("id") UUID id,@Valid @RequestBody Send input) { return MessageView.of(service.send(auth,id,input)); }
    @GetMapping("/{id}/messages") public ChatService.MessagePage messages(@AuthenticationPrincipal AuthPrincipal auth,@PathVariable("id") UUID id,@RequestParam(name="beforeCursor",required=false) String before,@RequestParam(name="afterCursor",required=false) String after,@RequestParam(name="limit",defaultValue="30") int limit) { return service.messages(auth,id,before,after,limit); }
    @PatchMapping("/{id}/read") public ReadView read(@AuthenticationPrincipal AuthPrincipal auth,@PathVariable("id") UUID id,@Valid @RequestBody Read input) { return service.read(auth,id,input.lastReadSeq()); }
}
