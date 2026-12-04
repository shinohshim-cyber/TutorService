package com.tutorservice.graph.dto;

import java.util.List;
import java.util.UUID;

public final class GraphDtos {
    private GraphDtos() {}

    public record Concept(String id, String label, List<String> aliases) {}
    public record Prerequisite(String before, String after) {}
    public record Catalog(String version, List<Concept> concepts, List<Prerequisite> prerequisites, String source) {}
    public record Observation(UUID id, UUID memoryId, String conceptId, String label, String kind,
                              double confidence, String expiresAt, long sourceRevision) {}
    public record Observations(List<Observation> items) {}
}
