package com.tutorservice.memory.service;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
@Component
public class MemoryPump {
 private final LongMemoryService service;
 public MemoryPump(LongMemoryService service){this.service=service;}
 @Scheduled(fixedDelay=1000,initialDelay=4000) public void recover(){try{service.recover();}catch(Exception ignored){}}
}
