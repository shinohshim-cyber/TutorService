package com.tutorservice.memory.dto;
import jakarta.validation.constraints.*;
import java.util.*;
public final class MemoryDtos {
 private MemoryDtos() {}
 public record Execution(@NotNull UUID workerId,@Min(1) int attempt,@Min(1) long fence,@Min(0) long epoch) {}
 public record Claim(@NotNull UUID workerId) {}
 public record Candidate(@NotNull UUID sourceId,@NotNull String type,@NotBlank String value) {}
 public record Stage(@NotNull UUID workerId,@Min(1) int attempt,@Min(1) long fence,@Min(0) long epoch,@NotNull @Size(max=16) List<@jakarta.validation.Valid Candidate> candidates) {}
 public record Edit(@Min(1) long revision,@NotBlank @Size(max=360) String value) {}
 public record Delete(@Min(1) long revision) {}
}
