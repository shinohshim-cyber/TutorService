package com.tutorservice.notification;
import com.tutorservice.common.web.PageResult;
import com.tutorservice.identity.security.AuthPrincipal;
import com.tutorservice.notification.dto.NotificationView;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/v1/notifications")
public class NotificationController {
    private final NotificationService service;
    public NotificationController(NotificationService service) { this.service=service; }
    @GetMapping public PageResult<NotificationView> list(@AuthenticationPrincipal AuthPrincipal auth,@RequestParam(name="cursor",required=false) String cursor,@RequestParam(name="limit",defaultValue="30") int limit) { return service.list(auth,cursor,limit); }
    @PatchMapping("/{id}/read") @ResponseStatus(HttpStatus.NO_CONTENT) public void read(@AuthenticationPrincipal AuthPrincipal auth,@PathVariable("id") UUID id) { service.read(auth,id); }
}
