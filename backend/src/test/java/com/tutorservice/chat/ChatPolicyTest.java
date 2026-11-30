package com.tutorservice.chat;
import com.tutorservice.chat.service.*;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.redis.core.StringRedisTemplate;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;
class ChatPolicyTest {
    @Test void canonicalBodyAndBytes() {
        assertEquals("hello\nworld",ChatService.canonical("  hello\r\nworld  "));
        assertEquals(8000,ChatService.canonical("a".repeat(8000)).length());
        assertThrows(ApiException.class,()->ChatService.canonical("가".repeat(2667)));
        assertThrows(ApiException.class,()->ChatService.canonical(" \n\t "));
        assertThrows(ApiException.class,()->ChatService.canonical("hidden\0text"));
    }
    @Test void signedCursorBindsRoomAndSequence() {
        var props=new AuthProperties("aa".repeat(32),"local","","","bb".repeat(32),"issuer","audience",true,List.of());
        var store=new RefreshStore(mock(StringRedisTemplate.class),props,mock(ApplicationEventPublisher.class));
        var cursor=new ChatCursor(store);UUID room=UUID.randomUUID();String encoded=cursor.encode(room,42);
        assertEquals(42,cursor.decode(room,encoded));
        assertThrows(ApiException.class,()->cursor.decode(UUID.randomUUID(),encoded));
        assertThrows(ApiException.class,()->cursor.decode(room,encoded.substring(0,encoded.length()-4)+"AAAA"));
        assertThrows(ApiException.class,()->cursor.decode(room,"invalid"));
    }
}
