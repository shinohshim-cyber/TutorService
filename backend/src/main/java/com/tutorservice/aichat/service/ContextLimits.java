package com.tutorservice.aichat.service;
import com.tutorservice.common.web.ApiException;
import java.nio.charset.StandardCharsets;
public final class ContextLimits {
    private ContextLimits() {}
    public static void question(String question) {
        if(question.getBytes(StandardCharsets.UTF_8).length>1600)
            throw new ApiException(413,"CONTEXT_LIMIT","질문이 너무 깁니다. 나누어 입력해 주세요.");
    }
    public static boolean correction(String question) {
        return java.util.regex.Pattern.compile("^\\s*(정정\\s*[:：]|정정합니다)").matcher(question).find();
    }
}
