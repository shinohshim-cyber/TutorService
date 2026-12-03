package com.tutorservice.rag.web;
import com.tutorservice.rag.dto.RagDtos.*;
import com.tutorservice.rag.service.RagService;
import com.tutorservice.identity.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/learning")
public class RagController {
 private final RagService service;
 public RagController(RagService service){this.service=service;}
 @PostMapping("/documents") @ResponseStatus(HttpStatus.ACCEPTED) public Object upload(@AuthenticationPrincipal AuthPrincipal a,@Valid @RequestBody Upload input){return service.upload(a,input);}
 @GetMapping("/documents") public Object list(@AuthenticationPrincipal AuthPrincipal a,@RequestParam(required=false) String cursor,@RequestParam(defaultValue="30") int limit){return service.list(a,cursor,limit);}
 @PostMapping("/documents/{id}/replace") @ResponseStatus(HttpStatus.ACCEPTED) public Object replace(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Replace input){return service.replace(a,id,input);}
 @PostMapping("/documents/{id}/reindex") @ResponseStatus(HttpStatus.ACCEPTED) public Object reindex(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Version input){return service.reindex(a,id,input);}
 @DeleteMapping("/documents/{id}") public Object delete(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Version input){return service.delete(a,id,input);}
 @PostMapping("/documents/{id}/grants") public Object grant(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Grant input){return service.grant(a,id,input.studentId(),true);}
 @DeleteMapping("/documents/{id}/grants/{student}") public Object revoke(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@PathVariable UUID student){return service.grant(a,id,student,false);}
 @GetMapping("/documents/{id}/chunks/{ordinal}") public Object chunk(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@PathVariable int ordinal,@RequestParam long revision){return service.chunk(a,id,revision,ordinal);}
 @PostMapping("/search") public Object search(@AuthenticationPrincipal AuthPrincipal a,@Valid @RequestBody Query input){return service.search(a,input.query(),input.strategy());}
 @GetMapping("/answers/{job}/sources") public Object sources(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID job){return service.sources(a,job);}
}
