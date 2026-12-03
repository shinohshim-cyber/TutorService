package com.tutorservice.graph;
import com.tutorservice.graph.service.GraphPolicy;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class GraphPolicyTest {
 @Test void rejectsCyclesAndUnknownEdges(){
  var concepts=List.<Map<String,Object>>of(Map.of("id","a"),Map.of("id","b"));
  GraphPolicy.validate(concepts,List.of(Map.of("before","a","after","b")));
  assertThrows(IllegalArgumentException.class,()->GraphPolicy.validate(concepts,List.of(Map.of("before","a","after","b"),Map.of("before","b","after","a"))));
  assertThrows(IllegalArgumentException.class,()->GraphPolicy.validate(concepts,List.of(Map.of("before","a","after","c"))));
 }
 @Test void specificAliasWinsObservationSeed(){
  var concepts=List.<Map<String,Object>>of(Map.of("id","fraction","aliases",List.of("분수")),Map.of("id","addition","aliases",List.of("분수 덧셈")));
  assertEquals("addition",GraphPolicy.seeds("분수 덧셈이 어려워요",concepts).getFirst());
  assertTrue(GraphPolicy.seeds("관계 없는 질문",concepts).isEmpty());
 }
}
