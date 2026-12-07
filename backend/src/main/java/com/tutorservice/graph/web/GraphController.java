package com.tutorservice.graph.web;
import com.tutorservice.graph.service.GraphService;
import com.tutorservice.graph.dto.GraphDtos.*;
import com.tutorservice.identity.security.AuthPrincipal;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/learning/graph")
public class GraphController {
 private final GraphService graph;public GraphController(GraphService graph){this.graph=graph;}
 @GetMapping("/catalog") public Catalog catalog(@AuthenticationPrincipal AuthPrincipal a){return graph.catalog(a);}
 @GetMapping("/observations") public Observations observations(@AuthenticationPrincipal AuthPrincipal a){return graph.observations(a);}
}
