package com.tutorservice.chat.socket;
import com.tutorservice.identity.security.AuthPrincipal;
import java.security.Principal;
import java.time.Instant;
public record SocketPrincipal(AuthPrincipal auth,Instant expiresAt) implements Principal {
    @Override public String getName() { return auth.userId().toString(); }
}
