package com.tutorservice.learning.web;
import com.tutorservice.learning.service.OverviewService;
import com.tutorservice.learning.dto.LearningDtos.Overview;
import com.tutorservice.identity.security.AuthPrincipal;
import com.tutorservice.common.web.ApiException;
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/learning/overview")
public class OverviewController {
 private final OverviewService service;public OverviewController(OverviewService service){this.service=service;}
 @GetMapping public Overview get(@AuthenticationPrincipal AuthPrincipal actor,@RequestParam Map<String,String> parameters){if(!parameters.isEmpty())throw ApiException.invalid();return service.get(actor);}
}
