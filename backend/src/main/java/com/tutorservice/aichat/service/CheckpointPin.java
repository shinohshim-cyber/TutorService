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
import io.lettuce.core.resource.DefaultClientResources;
import io.lettuce.core.resource.Delay;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;
@Component
public class CheckpointPin {
    private final LettuceConnectionFactory factory;
    private final StringRedisTemplate redis;
    private final DnsAddressResolverGroup resolver;
    private final DefaultClientResources resources;
    public CheckpointPin(@Value("${CHECKPOINT_REDIS_PASSWORD}") String password) {
        var server=new RedisStandaloneConfiguration("checkpoint-redis",6379);server.setPassword(password);
        var options=ClientOptions.builder().socketOptions(SocketOptions.builder().connectTimeout(Duration.ofSeconds(1)).build()).disconnectedBehavior(ClientOptions.DisconnectedBehavior.REJECT_COMMANDS).build();
        // Compose can assign a new address on restart. Do not retain its long DNS TTL.
        resolver=new DnsAddressResolverGroup(new DnsNameResolverBuilder().channelType(NioDatagramChannel.class).ttl(0,1).negativeTtl(0).queryTimeoutMillis(1000));
        resources=DefaultClientResources.builder().addressResolverGroup(resolver).reconnectDelay(Delay.constant(Duration.ofSeconds(1))).build();
        factory=new LettuceConnectionFactory(server,LettuceClientConfiguration.builder().clientResources(resources).clientOptions(options).commandTimeout(Duration.ofSeconds(2)).build());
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
    @PreDestroy public void close(){try{factory.destroy();}finally{resolver.close();resources.shutdown().awaitUninterruptibly();}}
}
