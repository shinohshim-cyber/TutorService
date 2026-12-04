package com.tutorservice.learning.dto;

import com.tutorservice.graph.dto.GraphDtos.Catalog;
import com.tutorservice.graph.dto.GraphDtos.Observations;
import java.util.List;

public final class LearningDtos {
    private LearningDtos() {}

    public record SessionTotals(long total, long open, long closed) {}
    public record JobCount(String status, long count) {}
    public record DailyActivity(String date, long questions, long completed) {}
    public record MemoryCount(String type, String status, long count) {}
    public record DocumentCount(boolean owned, String status, long count) {}
    public record Overview(String generatedAt, String timezone, SessionTotals sessions,
                           List<JobCount> jobs, List<DailyActivity> activity,
                           List<MemoryCount> memories, List<DocumentCount> documents,
                           Observations observations, boolean observationsPending, Catalog catalog) {}
}
