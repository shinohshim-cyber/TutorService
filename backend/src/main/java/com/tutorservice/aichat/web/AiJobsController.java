package com.tutorservice.aichat.web;
import com.tutorservice.aichat.dto.AiDtos.Send;
import com.tutorservice.aichat.dto.JobDtos.*;
import com.tutorservice.aichat.service.AiJobsService;
import com.tutorservice.identity.security.AuthPrincipal;
import jakarta.validation.Valid;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.http.*;
@RestController
public class AiJobsController {
    private final AiJobsService jobs;
    public AiJobsController(AiJobsService jobs){this.jobs=jobs;}
    @PostMapping("/api/v1/ai/sessions/{id}/messages") @ResponseStatus(HttpStatus.ACCEPTED) public Registered enqueue(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id,@Valid @RequestBody Send input){return jobs.enqueue(a,id,input);}
    @GetMapping("/api/v1/ai/jobs/{id}") public JobView get(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id){return jobs.get(a,id);}
    @GetMapping("/api/v1/ai/sessions/{id}/jobs") public List<JobView> list(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id){return jobs.list(a,id);}
    @PostMapping("/api/v1/ai/jobs/{id}/cancel") public JobView cancel(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id){return jobs.cancel(a,id);}
    @DeleteMapping("/api/v1/ai/sessions/{id}") @ResponseStatus(HttpStatus.ACCEPTED) public Map<String,Object> delete(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id){return jobs.delete(a,id);}
    @DeleteMapping("/api/v1/ai/sessions/{id}/context") @ResponseStatus(HttpStatus.ACCEPTED) public Map<String,Object> reset(@AuthenticationPrincipal AuthPrincipal a,@PathVariable("id") UUID id){return jobs.resetContext(a,id);}
    @PostMapping("/internal/v1/ai/jobs/{id}/claim") public ResponseEntity<Claimed> claim(@PathVariable("id") UUID id,@Valid @RequestBody Claim input){var c=jobs.claim(id,input);return c==null?ResponseEntity.noContent().build():ResponseEntity.ok(c);}
    @PostMapping("/internal/v1/ai/jobs/{id}/heartbeat") @ResponseStatus(HttpStatus.NO_CONTENT) public void heartbeat(@PathVariable("id") UUID id,@Valid @RequestBody Execution input){jobs.heartbeat(id,input);}
    @PostMapping("/internal/v1/ai/jobs/{id}/result") public JobView result(@PathVariable("id") UUID id,@Valid @RequestBody Result input){return jobs.result(id,input);}
    @PostMapping("/internal/v1/ai/jobs/{id}/failure") @ResponseStatus(HttpStatus.NO_CONTENT) public void failure(@PathVariable("id") UUID id,@Valid @RequestBody Failure input){jobs.failure(id,input);}
    @PostMapping("/internal/v1/ai/jobs/{id}/preview") @ResponseStatus(HttpStatus.NO_CONTENT) public void preview(@PathVariable("id") UUID id,@Valid @RequestBody Preview input){jobs.preview(id,input);}
    @GetMapping("/internal/v1/ai/metrics") public Map<String,Object> metrics(){return jobs.metrics();}
    @PostMapping("/internal/v1/ai/jobs/{id}/memory/load") public Object load(@PathVariable("id") UUID id,@Valid @RequestBody Execution input){return jobs.memory(id,input,null);}
    @PostMapping("/internal/v1/ai/jobs/{id}/memory/save") public Object save(@PathVariable("id") UUID id,@Valid @RequestBody Result input){return jobs.memory(id,new Execution(input.workerId(),input.generation(),input.attempt(),input.fence()),input);}
}
