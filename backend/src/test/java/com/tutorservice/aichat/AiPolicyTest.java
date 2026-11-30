package com.tutorservice.aichat;
import com.tutorservice.aichat.service.AiService;
import com.tutorservice.common.web.ApiException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class AiPolicyTest {
    @Test void questionAndAnswerUseSeparateUtf8Limits() {
        assertEquals("질문\n본문",AiService.question(" 질문\r\n본문 "));
        assertDoesNotThrow(()->AiService.question("가".repeat(666)));
        assertThrows(ApiException.class,()->AiService.question("가".repeat(667)));
        assertDoesNotThrow(()->AiService.answer("가".repeat(2666)));
        assertThrows(ApiException.class,()->AiService.answer("가".repeat(2667)));
        assertThrows(ApiException.class,()->AiService.answer("bad\0body"));
        assertThrows(ApiException.class,()->AiService.question(" "));
    }
}
