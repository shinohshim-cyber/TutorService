package com.tutorservice.chat.service;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.RefreshStore;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import org.springframework.stereotype.Component;
@Component
public class ChatCursor {
    private final RefreshStore signing;
    public ChatCursor(RefreshStore signing) { this.signing=signing; }
    public String encode(UUID room,long seq) {
        String value=room+":"+seq;return Base64.getUrlEncoder().withoutPadding().encodeToString((value+":"+signing.digest("chat-cursor:"+value)).getBytes(StandardCharsets.UTF_8));
    }
    public long decode(UUID room,String cursor) {
        try {
            if(cursor.length()>256) throw ApiException.invalid();
            String[] parts=new String(Base64.getUrlDecoder().decode(cursor),StandardCharsets.UTF_8).split(":");
            if(parts.length!=3||!room.toString().equals(parts[0])||!MessageDigest.isEqual(parts[2].getBytes(StandardCharsets.UTF_8),signing.digest("chat-cursor:"+parts[0]+":"+parts[1]).getBytes(StandardCharsets.UTF_8))) throw ApiException.invalid();
            long seq=Long.parseLong(parts[1]);if(seq<0) throw ApiException.invalid();return seq;
        } catch(IllegalArgumentException e) { throw ApiException.invalid(); }
    }
}
