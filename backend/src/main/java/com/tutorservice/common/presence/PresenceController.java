package com.tutorservice.common.presence;
import com.tutorservice.identity.security.AuthPrincipal;
import com.tutorservice.common.dto.PresenceStatus;
import java.util.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController
public class PresenceController {
    private final PresenceService service;
    public PresenceController(PresenceService service) { this.service=service; }
    @GetMapping("/api/v1/presence") public List<PresenceStatus> query(@AuthenticationPrincipal AuthPrincipal auth,@RequestParam("userIds") List<UUID> ids) { return service.query(auth,ids); }
}
