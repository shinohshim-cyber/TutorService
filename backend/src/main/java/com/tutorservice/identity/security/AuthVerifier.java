package com.tutorservice.identity.security;

import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.repository.UserRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.security.oauth2.jwt.JwtException;
import org.springframework.stereotype.Service;

@Service
public class AuthVerifier {
    private final JwtService jwt; private final RefreshStore sessions; private final UserRepository users;
    public record Verified(AuthPrincipal principal,Instant expiresAt) {}
    public AuthVerifier(JwtService jwt,RefreshStore sessions,UserRepository users) { this.jwt=jwt;this.sessions=sessions;this.users=users; }
    public Verified token(String value) {
        try {
            if(value==null||!value.startsWith("Bearer ")||value.length()>4096) throw ApiException.unauthorized();
            var j=jwt.decode(value.substring(7));
            var auth=new AuthPrincipal(UUID.fromString(j.getSubject()),UUID.fromString(j.getClaimAsString("sid")),((Number)j.getClaim("ver")).longValue());
            current(auth);return new Verified(auth,j.getExpiresAt());
        } catch(JwtException|IllegalArgumentException e) { throw ApiException.unauthorized(); }
    }
    public void current(AuthPrincipal auth) {
        var s=sessions.session(auth.family());var u=users.authState(auth.userId()).filter(x->"ACTIVE".equals(x.getStatus())).orElseThrow(ApiException::unauthorized);
        if(!s.userId().equals(auth.userId())||s.version()!=auth.version()||u.getSessionVersion()!=auth.version()) throw ApiException.unauthorized();
    }
}
