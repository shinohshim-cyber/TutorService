package com.tutorservice.aichat.service;
import com.tutorservice.common.web.ApiException;
import jakarta.annotation.PreDestroy;
import java.time.Duration;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.connection.*;
import org.springframework.data.redis.connection.lettuce.*;
import org.springframework.data.redis.core.*;
import org.springframework.stereotype.Component;
import io.lettuce.core.ClientOptions;
import io.lettuce.core.SocketOptions;
@Component
public class CheckpointPin {
    private final LettuceConnectionFactory factory;
    private final StringRedisTemplate redis;
    public CheckpointPin(@Value("${CHECKPOINT_REDIS_PASSWORD}") String password) {
        var server=new RedisStandaloneConfiguration("checkpoint-redis",6379);server.setPassword(password);
        var options=ClientOptions.builder().socketOptions(SocketOptions.builder().connectTimeout(Duration.ofSeconds(1)).build()).disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS).build();
        factory=new LettuceConnectionFactory(server,LettuceClientConfiguration.builder().clientOptions(options).commandTimeout(Duration.ofSeconds(2)).build());
        factory.afterPropertiesSet();factory.start();redis=new StringRedisTemplate(factory);
    }
    public void pin(UUID session) {
        try {
            redis.execute((RedisCallback<Void>) connection->{
                connection.ping();
                for(String prefix:List.of("checkpoint","checkpoint_latest","checkpoint_write","write_keys_zset")) {
                    try(var cursor=connection.keyCommands().scan(ScanOptions.scanOptions().match(prefix+":"+session+"-*").count(100).build())) {
                        while(cursor.hasNext()) connection.keyCommands().persist(cursor.next());
                    }
                }
                return null;
            });
        } catch(Exception e) {throw ApiException.unavailable();}
    }
    @PreDestroy public void close(){factory.destroy();}
}
