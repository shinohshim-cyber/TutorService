package com.tutorservice.graph.service;
import org.springframework.context.annotation.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;
@Component
public class GraphPump {
 private final GraphService service;public GraphPump(GraphService service){this.service=service;}
 @Scheduled(fixedDelay=250,initialDelay=5000,scheduler="graphScheduler") public void tick(){try{service.pump();}catch(Exception ignored){}}
 @Configuration static class Config{@Bean ThreadPoolTaskScheduler graphScheduler(){var s=new ThreadPoolTaskScheduler();s.setPoolSize(1);s.setThreadNamePrefix("graph-projection-");return s;}}
}
