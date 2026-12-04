package com.tutorservice.common.presence;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.common.dto.PresenceStatus;
import com.tutorservice.identity.security.*;
import java.time.*;
import java.util.*;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
@Service
public class PresenceService {
    private final StringRedisTemplate redis;private final PresenceRepository scope;private final AuthVerifier verifier;
    public PresenceService(StringRedisTemplate redis,PresenceRepository scope,AuthVerifier verifier) { this.redis=redis;this.scope=scope;this.verifier=verifier; }
    private String key(UUID user) { return "tutor:presence:"+user; }
    public void touch(UUID user,String connection) { try { redis.opsForZSet().add(key(user),connection,Instant.now().plusSeconds(60).toEpochMilli());redis.expire(key(user),Duration.ofSeconds(90)); } catch(DataAccessException e) { throw ApiException.unavailable(); } }
    public void remove(UUID user,String connection) { try { redis.opsForZSet().remove(key(user),connection); } catch(DataAccessException ignored) {} }
    public List<PresenceStatus> query(AuthPrincipal auth,List<UUID> ids) {
        verifier.current(auth);if(ids==null||ids.isEmpty()||ids.size()>50) throw ApiException.invalid();
        for(UUID id:ids) if(!scope.allowed(auth.userId(),id)) throw ApiException.missing();
        try { return ids.stream().distinct().map(id->{redis.opsForZSet().removeRangeByScore(key(id),0,Instant.now().toEpochMilli());Long count=redis.opsForZSet().zCard(key(id));return new PresenceStatus(id,count!=null&&count>0);}).toList(); }
        catch(DataAccessException e) { throw ApiException.unavailable(); }
    }
}
