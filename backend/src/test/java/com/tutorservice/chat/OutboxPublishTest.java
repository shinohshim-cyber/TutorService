package com.tutorservice.chat;

import com.tutorservice.common.outbox.*;
import java.time.Instant;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.*;
import org.springframework.data.redis.connection.stream.RecordId;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class OutboxPublishTest {
    @Test void partialRedisFailureSettlesOnlyConfirmedWrites() {
        var repo=mock(OutboxRepository.class);var redis=mock(StringRedisTemplate.class,RETURNS_DEEP_STUBS);
        UUID lease=UUID.randomUUID();var first=event(lease);var second=event(lease);var third=event(lease);var batch=List.of(first,second,third);
        when(repo.claim(50)).thenReturn(batch);
        when(redis.opsForStream().add(eq(OutboxPump.STREAM),anyMap())).thenReturn(RecordId.of("1-0")).thenThrow(new IllegalStateException("controlled outage"));
        var pump=new OutboxPump(repo,redis,null,null,null);pump.publish();
        verify(repo).finish(batch,Set.of(first.id()));
        verify(redis.opsForStream(),times(2)).add(eq(OutboxPump.STREAM),anyMap());
    }
    @Test void settlementFailureLeavesDurableLeaseForRecovery() {
        var repo=mock(OutboxRepository.class);var redis=mock(StringRedisTemplate.class,RETURNS_DEEP_STUBS);var event=event(UUID.randomUUID());var batch=List.of(event);
        when(repo.claim(50)).thenReturn(batch);when(redis.opsForStream().add(eq(OutboxPump.STREAM),anyMap())).thenReturn(RecordId.of("1-0"));
        doThrow(new IllegalStateException("controlled database outage")).when(repo).finish(batch,Set.of(event.id()));
        assertDoesNotThrow(()->new OutboxPump(repo,redis,null,null,null).publish());verify(repo).finish(batch,Set.of(event.id()));
        verify(repo,times(1)).claim(50);
    }
    private OutboxRepository.Event event(UUID lease) {return new OutboxRepository.Event(UUID.randomUUID(),UUID.randomUUID(),UUID.randomUUID(),UUID.randomUUID(),1,"CHAT_MESSAGE",Instant.now(),lease);}
}
