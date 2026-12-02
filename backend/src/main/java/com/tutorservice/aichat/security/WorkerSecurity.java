package com.tutorservice.aichat.security;
import com.nimbusds.jwt.SignedJWT;
import com.nimbusds.jose.crypto.MACVerifier;
import com.tutorservice.common.web.ApiErrors;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.*;
import java.time.Instant;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import org.springframework.context.annotation.*;
import org.springframework.core.annotation.Order;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.filter.OncePerRequestFilter;
@Configuration
public class WorkerSecurity {
    @Bean @Order(1) SecurityFilterChain workerChain(HttpSecurity http,@Value("${AI_WORKER_JWT_KEY}") String secret) throws Exception {
        return internal(http,secret,"/internal/v1/ai/**","tutor-worker","ai-worker","ai:worker");
    }
    @Bean @Order(2) SecurityFilterChain memoryChain(HttpSecurity http,@Value("${AI_MEMORY_WORKER_JWT_KEY}") String secret) throws Exception {
        return internal(http,secret,"/internal/v1/memory/**","tutor-memory-worker","memory-worker","memory:worker");
    }
    private SecurityFilterChain internal(HttpSecurity http,String secret,String path,String issuer,String subject,String scope) throws Exception {
        byte[] key=HexFormat.of().parseHex(secret);if(key.length!=32) throw new IllegalArgumentException("Worker key invalid");
        return http.securityMatcher(path).csrf(AbstractHttpConfigurer::disable).httpBasic(AbstractHttpConfigurer::disable).formLogin(AbstractHttpConfigurer::disable).logout(AbstractHttpConfigurer::disable).requestCache(AbstractHttpConfigurer::disable).sessionManagement(s->s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .addFilterBefore(new OncePerRequestFilter(){
                @Override protected void doFilterInternal(HttpServletRequest q,HttpServletResponse s,FilterChain chain) throws IOException,ServletException {
                    s.setHeader("Cache-Control","no-store");byte[] body=q.getInputStream().readNBytes(16385);if(body.length>16384) {ApiErrors.write(s,413,"PAYLOAD_TOO_LARGE");return;}
                    try {
                        String bearer=q.getHeader("Authorization");if(bearer==null||!bearer.startsWith("Bearer ")||bearer.length()>4096) throw new IllegalArgumentException("FORMAT");
                        var jwt=SignedJWT.parse(bearer.substring(7));if(!jwt.getHeader().getAlgorithm().getName().equals("HS256")||!jwt.verify(new MACVerifier(key))) throw new IllegalArgumentException("SIGNATURE");
                        var c=jwt.getJWTClaimsSet();Instant now=Instant.now();
                        if(!issuer.equals(c.getIssuer())||!List.of("tutor-spring").equals(c.getAudience())||!subject.equals(c.getSubject())||!scope.equals(c.getStringClaim("scope"))) throw new IllegalArgumentException("CLAIMS");
                        if(c.getIssueTime()==null||c.getExpirationTime()==null||c.getNotBeforeTime()==null||!c.getExpirationTime().toInstant().isAfter(now)||c.getIssueTime().toInstant().isAfter(now)||!c.getNotBeforeTime().equals(c.getIssueTime())||java.time.Duration.between(c.getIssueTime().toInstant(),c.getExpirationTime().toInstant()).getSeconds()>30||!c.getExpirationTime().after(c.getIssueTime())) throw new IllegalArgumentException("TIME");
                        UUID.fromString(c.getJWTID());String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(body));if(!MessageDigest.isEqual(hash.getBytes(StandardCharsets.UTF_8),c.getStringClaim("bodyHash").getBytes(StandardCharsets.UTF_8))) throw new IllegalArgumentException("HASH");
                    } catch(Exception e) {String reason=Set.of("FORMAT","SIGNATURE","CLAIMS","TIME","HASH").contains(String.valueOf(e.getMessage()))?e.getMessage():"INVALID";org.slf4j.LoggerFactory.getLogger(WorkerSecurity.class).debug("Worker authentication rejected: {}",reason);ApiErrors.write(s,401,"WORKER_UNAUTHENTICATED");return;}
                    chain.doFilter(new HttpServletRequestWrapper(q){
                        @Override public ServletInputStream getInputStream(){var in=new ByteArrayInputStream(body);return new ServletInputStream(){public int read(){return in.read();} public int read(byte[] b,int o,int l){return in.read(b,o,l);}public boolean isReady(){return true;}public boolean isFinished(){return in.available()==0;}public void setReadListener(ReadListener l){throw new UnsupportedOperationException();}};}
                        @Override public BufferedReader getReader(){return new BufferedReader(new InputStreamReader(getInputStream(),StandardCharsets.UTF_8));}
                    },s);
                }
            },org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter.class).authorizeHttpRequests(a->a.anyRequest().permitAll()).build();
    }
}
