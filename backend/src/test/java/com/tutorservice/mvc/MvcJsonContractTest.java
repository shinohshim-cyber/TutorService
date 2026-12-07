package com.tutorservice.mvc;

import com.tutorservice.aichat.dto.AiDtos;
import com.tutorservice.chat.dto.ChatDtos;
import com.tutorservice.common.dto.PresenceStatus;
import com.tutorservice.graph.dto.GraphDtos.*;
import com.tutorservice.learning.dto.LearningDtos.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class MvcJsonContractTest {
    private final JsonMapper json = JsonMapper.builder().build();

    private void equalJson(String expected, Object value) {
        assertEquals(json.readTree(expected), json.readTree(json.writeValueAsString(value)));
    }

    @Test void emptyHistoriesPreserveNullCursorsAndFieldNames() {
        equalJson("""
            {"items":[],"nextCursor":null,"hasMore":false,"beforeCursor":null,"afterCursor":"zero"}
            """, new ChatDtos.MessagePage(List.of(), null, false, null, "zero"));
        equalJson("""
            {"items":[],"nextCursor":null,"hasMore":false}
            """, new AiDtos.History(List.of(), null, false));
        equalJson("""
            {"userId":"00000000-0000-0000-0000-000000000001","online":true}
            """, new PresenceStatus(new UUID(0, 1), true));
    }

    @Test void overviewPreservesNestedContractAndLongCounts() {
        var catalog = new Catalog("foundation-math-v1", List.of(new Concept("a", "분수", List.of("분수"))),
                                  List.of(new Prerequisite("a", "b")), "자체 작성 초기 학습 개념 카탈로그");
        var observation = new Observation(new UUID(0, 1), new UUID(0, 2), "a", "분수", "SELF_REPORTED_DIFFICULTY",
                                          .875, "2026-12-05T00:00:00Z", 3);
        var overview = new Overview("2026-12-04T00:00:00Z", "Asia/Seoul", new SessionTotals(3_000_000_000L, 1, 2),
            List.of(new JobCount("SUCCEEDED", 4)), List.of(new DailyActivity("2026-12-04", 4, 3)),
            List.of(new MemoryCount("WEAKNESS", "ACTIVE", 1)), List.of(new DocumentCount(true, "READY", 2)),
            new Observations(List.of(observation)), false, catalog);
        equalJson("""
            {"generatedAt":"2026-12-04T00:00:00Z","timezone":"Asia/Seoul",
             "sessions":{"total":3000000000,"open":1,"closed":2},
             "jobs":[{"status":"SUCCEEDED","count":4}],"activity":[{"date":"2026-12-04","questions":4,"completed":3}],
             "memories":[{"type":"WEAKNESS","status":"ACTIVE","count":1}],"documents":[{"owned":true,"status":"READY","count":2}],
             "observations":{"items":[{"id":"00000000-0000-0000-0000-000000000001","memoryId":"00000000-0000-0000-0000-000000000002",
              "conceptId":"a","label":"분수","kind":"SELF_REPORTED_DIFFICULTY","confidence":0.875,"expiresAt":"2026-12-05T00:00:00Z","sourceRevision":3}]},
             "observationsPending":false,"catalog":{"version":"foundation-math-v1","concepts":[{"id":"a","label":"분수","aliases":["분수"]}],
              "prerequisites":[{"before":"a","after":"b"}],"source":"자체 작성 초기 학습 개념 카탈로그"}}
            """, overview);
    }
}
