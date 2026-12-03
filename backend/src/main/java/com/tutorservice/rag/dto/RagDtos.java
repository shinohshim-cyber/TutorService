package com.tutorservice.rag.dto;
import jakarta.validation.constraints.*;
import java.util.UUID;
public final class RagDtos {
 private RagDtos(){}
 public record Upload(@NotNull UUID clientDocumentId,@NotBlank @Size(max=100) String filename,@NotBlank String mediaType,@NotBlank @Size(max=174764) String contentBase64){}
 public record Replace(@Min(1) long revision,@NotBlank @Size(max=100) String filename,@NotBlank String mediaType,@NotBlank @Size(max=174764) String contentBase64){}
 public record Version(@Min(1) long revision){}
 public record Grant(@NotNull UUID studentId){}
 public record Query(@NotBlank @Size(max=1600) String query,@Pattern(regexp="VECTOR|HYBRID") String strategy){}
}
