package com.tutorservice.aichat;

import com.tutorservice.aichat.service.AiJobEvents;
import com.tutorservice.aichat.entity.AiJob;
import com.tutorservice.aichat.dto.JobDtos.Preview;
import java.time.Instant;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AiPreviewDeliveryTest {
    @Test void durableDeliveryFailureRemainsVisibleForOutboxRetry() {
        var socket=mock(SimpMessagingTemplate.class);
        doThrow(new MessageDeliveryException("transport unavailable")).when(socket).convertAndSendToUser(anyString(),anyString(),any(),anyMap());
        var events=new AiJobEvents(socket);
        assertThrows(MessageDeliveryException.class,()->events.send(UUID.randomUUID(),UUID.randomUUID(),"AI_FINAL",Map.of("status","SUCCEEDED"),null));
        var now=Instant.now();var worker=UUID.randomUUID();
        var job=new AiJob(UUID.randomUUID(),UUID.randomUUID(),1,1,"RUNNING",1,1,worker,now.plusSeconds(60),now,now.plusSeconds(300),null,null,null,0);
        assertDoesNotThrow(()->events.preview(UUID.randomUUID(),job,new Preview(worker,1,1,1,1,"가상 preview")));
    }
}
