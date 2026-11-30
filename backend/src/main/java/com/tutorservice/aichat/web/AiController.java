package com.tutorservice.aichat.web;
import com.tutorservice.aichat.dto.AiDtos.*;
import com.tutorservice.aichat.service.AiService;
import com.tutorservice.common.web.PageResult;
import com.tutorservice.identity.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/v1/ai/sessions")
public class AiController {
    private final AiService service;
    public AiController(AiService service) { this.service=service; }
    @PostMapping @ResponseStatus(HttpStatus.CREATED) public Session create(@AuthenticationPrincipal AuthPrincipal a,@Valid @RequestBody Create input) { return service.create(a,input.title()); }
    @GetMapping public PageResult<Session> list(@AuthenticationPrincipal AuthPrincipal a,@RequestParam(name="cursor",required=false) String cursor,@RequestParam(name="limit",defaultValue="30") int limit) { return service.list(a,cursor,limit); }
    @GetMapping("/{id}") public Session get(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id) { return service.get(a,id); }
    @PostMapping("/{id}/close") public Session close(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id) { return service.close(a,id); }
    @GetMapping("/{id}/messages") public AiService.History messages(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id,@RequestParam(name="cursor",required=false) String cursor,@RequestParam(name="limit",defaultValue="30") int limit) { return service.messages(a,id,cursor,limit); }
    @PostMapping("/{id}/turns") public Turn send(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id,@Valid @RequestBody Send input) { return service.send(a,id,input); }
}
