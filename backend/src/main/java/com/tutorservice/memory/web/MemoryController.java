package com.tutorservice.memory.web;
import com.tutorservice.memory.dto.MemoryDtos.*;
import com.tutorservice.memory.service.LongMemoryService;
import com.tutorservice.identity.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.*;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController
public class MemoryController {
 private final LongMemoryService service;
 public MemoryController(LongMemoryService service){this.service=service;}
 @GetMapping("/api/v1/ai/memories") public Object list(@AuthenticationPrincipal AuthPrincipal a,@RequestParam(required=false) String cursor,@RequestParam(defaultValue="30") int limit){return service.list(a,cursor,limit);}
 @PatchMapping("/api/v1/ai/memories/{id}") public Object edit(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Edit input){return service.edit(a,id,input);}
 @DeleteMapping("/api/v1/ai/memories/{id}") public Object delete(@AuthenticationPrincipal AuthPrincipal a,@PathVariable UUID id,@Valid @RequestBody Delete input){return service.delete(a,id,input);}
 @PostMapping("/internal/v1/memory/claim") public ResponseEntity<Object> claim(@Valid @RequestBody Claim input){var result=service.claim(input);return result==null?ResponseEntity.noContent().build():ResponseEntity.ok(result);}
 @PostMapping("/internal/v1/memory/jobs/{id}/stage") @ResponseStatus(HttpStatus.NO_CONTENT) public void stage(@PathVariable UUID id,@Valid @RequestBody Stage input){service.stage(id,input);}
 @PostMapping("/internal/v1/memory/jobs/{id}/complete") public Object finish(@PathVariable UUID id,@Valid @RequestBody Execution input){return service.finish(id,input);}
}
