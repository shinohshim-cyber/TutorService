package com.tutorservice.aichat;
import com.tutorservice.aichat.service.ContextLimits;
import com.tutorservice.common.web.ApiException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class ContextLimitsTest {
    @Test void utf8QuestionBudgetNeverTruncatesMultibyteInput() {
        assertDoesNotThrow(()->ContextLimits.question("a".repeat(1600)));
        assertDoesNotThrow(()->ContextLimits.question("가".repeat(533)));
        assertThrows(ApiException.class,()->ContextLimits.question("가".repeat(534)));
        assertTrue(ContextLimits.correction("정정: 함수입니다."));
        assertTrue(ContextLimits.correction(" 정정합니다. 함수입니다."));
        assertFalse(ContextLimits.correction("예전 정정 문장을 설명해 주세요."));
    }
}
