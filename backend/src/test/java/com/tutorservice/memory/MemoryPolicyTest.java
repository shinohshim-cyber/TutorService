package com.tutorservice.memory;
import com.tutorservice.memory.service.MemoryPolicy;
import com.tutorservice.common.web.ApiException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class MemoryPolicyTest {
    @Test void sensitiveSourcesAndOversizedUtf8CannotBecomeMemories() {
        for(String value:new String[]{"목표는 분수입니다. 전화 010-1234-5678", "건강 치료 목표", "password=secret", "성격 분석", "abc@example.com"})
            assertFalse(MemoryPolicy.safe(value));
        assertThrows(ApiException.class,()->MemoryPolicy.value("GOAL","가".repeat(121)));
        assertDoesNotThrow(()->MemoryPolicy.value("GOAL","가".repeat(120)));
        assertFalse(MemoryPolicy.explicit("WEAKNESS","당신은 수학이 부족합니다."));
        assertTrue(MemoryPolicy.explicit("WEAKNESS","통분이 어려워요."));
    }
    @Test void canonicalIdentityTypeRetentionAndDecay() {
        assertEquals(MemoryPolicy.fingerprint("GOAL","  A  분수 "),MemoryPolicy.fingerprint("GOAL","a 분수"));
        assertNotEquals(MemoryPolicy.fingerprint("GOAL","분수"),MemoryPolicy.fingerprint("PREFERENCE","분수"));
        assertEquals(90,MemoryPolicy.days("WEAKNESS"));
        assertEquals(180,MemoryPolicy.days("GOAL"));
        assertEquals(180,MemoryPolicy.days("PROGRESS"));
        assertEquals(365,MemoryPolicy.days("PREFERENCE"));
        assertTrue(MemoryPolicy.decay(1,90)<MemoryPolicy.decay(1,1));
        assertEquals(1,MemoryPolicy.decay(1,-1));
    }
}
