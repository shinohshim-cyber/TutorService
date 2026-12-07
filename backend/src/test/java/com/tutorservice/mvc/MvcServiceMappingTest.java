package com.tutorservice.mvc;

import com.tutorservice.aichat.repository.AiRepository;
import com.tutorservice.aichat.service.AiGateway;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.graph.dto.GraphDtos.*;
import com.tutorservice.graph.repository.GraphRepository;
import com.tutorservice.graph.service.GraphService;
import com.tutorservice.identity.security.AuthPrincipal;
import com.tutorservice.identity.security.AuthVerifier;
import com.tutorservice.learning.repository.OverviewRepository;
import com.tutorservice.learning.service.OverviewService;
import com.tutorservice.memory.repository.LongMemoryRepository;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.SimpleTransactionStatus;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class MvcServiceMappingTest {
    private final AuthPrincipal actor = new AuthPrincipal(new UUID(0, 1), new UUID(0, 2), 0);
    private final OverviewRepository repository = mock(OverviewRepository.class);
    private final AiRepository students = mock(AiRepository.class);
    private final AuthVerifier auth = mock(AuthVerifier.class);
    private final GraphService graph = mock(GraphService.class);

    private PlatformTransactionManager manager() {
        var manager = mock(PlatformTransactionManager.class);
        when(manager.getTransaction(any())).thenAnswer(call -> new SimpleTransactionStatus());
        return manager;
    }

    private OverviewService service() {
        return new OverviewService(repository, students, auth, graph, manager());
    }

    @Test void overviewMapsOnlyPublicFieldsAndKeepsLongCounts() {
        when(repository.now()).thenReturn("2026-12-04T00:00:00Z");
        when(repository.sessions(actor.userId())).thenReturn(Map.of("total", 3_000_000_000L, "open", 1L, "closed", 2L, "internal", "hidden"));
        when(repository.jobs(actor.userId())).thenReturn(List.of(Map.of("status", "SUCCEEDED", "count", 4L, "student_id", "hidden")));
        when(repository.activity(actor.userId())).thenReturn(List.of(Map.of("date", "2026-12-04", "questions", 4L, "completed", 3L)));
        when(repository.memories(actor.userId())).thenReturn(List.of(Map.of("type", "WEAKNESS", "status", "ACTIVE", "count", 1L)));
        when(repository.documents(actor.userId())).thenReturn(List.of(Map.of("owned", true, "status", "READY", "count", 2L)));
        when(graph.observations(actor)).thenReturn(new Observations(List.of()));
        when(graph.catalog(actor)).thenReturn(new Catalog("v1", List.of(), List.of(), "source"));

        var result = service().get(actor);
        assertEquals(3_000_000_000L, result.sessions().total());
        assertEquals(4, result.jobs().getFirst().count());
        assertTrue(result.documents().getFirst().owned());
        var json = JsonMapper.builder().build().writeValueAsString(result);
        assertFalse(json.contains("internal"));
        assertFalse(json.contains("student_id"));
        var order = inOrder(students, auth, repository);
        order.verify(students).student(actor, true);
        order.verify(auth).current(actor);
        order.verify(repository).now();
    }

    @Test void revokedActorCannotReadAggregatesOrGraph() {
        doThrow(ApiException.unauthorized()).when(auth).current(actor);
        assertThrows(ApiException.class, () -> service().get(actor));
        verify(students).student(actor, true);
        verifyNoInteractions(repository, graph);
    }

    @Test void nonStudentCannotReadAggregatesOrGraph() {
        doThrow(ApiException.missing()).when(students).student(actor, true);
        assertThrows(ApiException.class, () -> service().get(actor));
        verifyNoInteractions(auth, repository, graph);
    }

    @Test void graphRowsKeepPublicIdsAliasesAndProvenanceWithoutInternalColumns() {
        var rows = mock(GraphRepository.class);
        var memories = mock(LongMemoryRepository.class);
        var service = new GraphService(rows, memories, students, auth, mock(AiGateway.class), manager());
        when(rows.concepts()).thenReturn(List.of(Map.of("id", "a", "label", "분수", "aliases", List.of("분수"), "internal", "hidden")));
        when(rows.edges()).thenReturn(List.of(Map.of("before", "a", "after", "b", "internal", "hidden")));
        when(rows.observations(actor.userId())).thenReturn(List.of(Map.of(
            "id", new UUID(0, 3), "memory_id", new UUID(0, 4), "concept_id", "a",
            "confidence", new BigDecimal("0.875"), "expires_at", Timestamp.from(Instant.parse("2026-12-05T00:00:00Z")),
            "source_revision", 3L, "student_id", "hidden")));
        var catalog = service.catalog(actor);
        var observations = service.observations(actor);
        assertEquals(List.of("분수"), catalog.concepts().getFirst().aliases());
        var observation = observations.items().getFirst();
        assertEquals(new UUID(0, 4), observation.memoryId());
        assertEquals(.875, observation.confidence());
        assertEquals("2026-12-05T00:00:00Z", observation.expiresAt());
        assertEquals(3L, observation.sourceRevision());
        var mapper = JsonMapper.builder().build();
        assertFalse(mapper.writeValueAsString(catalog).contains("internal"));
        assertFalse(mapper.writeValueAsString(observations).contains("student_id"));
        var order = inOrder(students, auth, memories, rows);
        order.verify(students).student(actor, true);
        order.verify(auth).current(actor);
        order.verify(memories).control(actor.userId());
        order.verify(rows).concepts();
    }
}
