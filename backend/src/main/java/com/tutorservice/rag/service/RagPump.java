package com.tutorservice.rag.service;
import org.springframework.context.annotation.*;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Component;
@Component
public class RagPump {
 private final RagService service;
 public RagPump(RagService service){this.service=service;}
 @Scheduled(fixedDelay=500,initialDelay=5000,scheduler="ragScheduler") public void tick(){try{service.pump();}catch(Exception ignored){}}
 @Configuration static class Config {
  @Bean ThreadPoolTaskScheduler ragScheduler(){var s=new ThreadPoolTaskScheduler();s.setPoolSize(1);s.setThreadNamePrefix("rag-ingestion-");return s;}
 }
}
