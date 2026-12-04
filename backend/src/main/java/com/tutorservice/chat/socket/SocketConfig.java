package com.tutorservice.chat.socket;

import com.tutorservice.chat.service.ChatService;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.*;
import org.springframework.messaging.*;
import org.springframework.messaging.simp.*;
import org.springframework.messaging.simp.config.*;
import org.springframework.messaging.simp.stomp.*;
import org.springframework.messaging.support.*;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.web.socket.*;
import org.springframework.web.socket.config.annotation.*;
import org.springframework.web.socket.handler.*;
import org.springframework.web.socket.server.HandshakeInterceptor;
import org.springframework.http.server.*;
import org.springframework.web.socket.messaging.StompSubProtocolErrorHandler;

@Configuration
@EnableScheduling
@EnableWebSocketMessageBroker
public class SocketConfig implements WebSocketMessageBrokerConfigurer {
    private final AuthProperties props;private final AuthVerifier verifier;private final SocketRegistry sockets;private final ChatService chat;
    private final ObjectProvider<MessageChannel> outbound;
    private final RefreshStore limits;
    private final ObjectProvider<com.tutorservice.aichat.service.AiJobsService> aiJobs;
    private final com.tutorservice.aichat.repository.AiJobRepository aiScope;
    public SocketConfig(AuthProperties props,AuthVerifier verifier,SocketRegistry sockets,ChatService chat,RefreshStore limits,@Qualifier("clientOutboundChannel") ObjectProvider<MessageChannel> outbound,ObjectProvider<com.tutorservice.aichat.service.AiJobsService> aiJobs,com.tutorservice.aichat.repository.AiJobRepository aiScope) { this.props=props;this.verifier=verifier;this.sockets=sockets;this.chat=chat;this.outbound=outbound;this.limits=limits;this.aiJobs=aiJobs;this.aiScope=aiScope; }
    @Override public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.setErrorHandler(new StompSubProtocolErrorHandler() {
            @Override public Message<byte[]> handleClientMessageProcessingError(Message<byte[]> client,Throwable error) {
                var headers=StompHeaderAccessor.create(StompCommand.ERROR);headers.setMessage("Request rejected");headers.setContentType(MediaType.APPLICATION_JSON);
                return MessageBuilder.createMessage("{\"code\":\"STOMP_REJECTED\"}".getBytes(StandardCharsets.UTF_8),headers.getMessageHeaders());
            }
        });
        registry.addEndpoint("/ws").setAllowedOrigins(props.allowedOrigins().toArray(String[]::new)).addInterceptors(new HandshakeInterceptor() {
            @Override public boolean beforeHandshake(ServerHttpRequest request,ServerHttpResponse response,WebSocketHandler handler,Map<String,Object> attrs) {
                return request.getURI().getRawQuery()==null&&props.allowedOrigins().contains(request.getHeaders().getOrigin());
            }
            @Override public void afterHandshake(ServerHttpRequest r,ServerHttpResponse s,WebSocketHandler h,Exception e) {}
        });
    }
    @Override public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue").setHeartbeatValue(new long[]{10000,10000}).setTaskScheduler(brokerHeartbeatScheduler());
        registry.setApplicationDestinationPrefixes("/app");registry.setUserDestinationPrefix("/user");registry.setPreservePublishOrder(true);
    }
    @Bean public ThreadPoolTaskScheduler brokerHeartbeatScheduler() { var s=new ThreadPoolTaskScheduler();s.setPoolSize(1);s.setThreadNamePrefix("stomp-heartbeat-");return s; }
    @Bean public ThreadPoolTaskScheduler taskScheduler() { var s=new ThreadPoolTaskScheduler();s.setPoolSize(3);s.setThreadNamePrefix("tutor-scheduled-");return s; }
    @Override public void configureWebSocketTransport(WebSocketTransportRegistration registration) {
        registration.setMessageSizeLimit(16384).setSendBufferSizeLimit(131072).setSendTimeLimit(10000).setTimeToFirstMessage(10000);
        registration.addDecoratorFactory(handler->new WebSocketHandlerDecorator(handler) {
            @Override public void afterConnectionEstablished(WebSocketSession session) throws Exception { sockets.opened(session);super.afterConnectionEstablished(session); }
            @Override public void afterConnectionClosed(WebSocketSession session,CloseStatus status) throws Exception { sockets.removed(session.getId());super.afterConnectionClosed(session,status); }
        });
    }
    @Override public void configureClientInboundChannel(ChannelRegistration registration) {
        registration.interceptors(new ExecutorChannelInterceptor() {
            @Override public void afterMessageHandled(Message<?> message,MessageChannel channel,MessageHandler handler,Exception error) {
                if(error!=null||!(handler instanceof org.springframework.messaging.simp.user.UserDestinationMessageHandler)) return;
                var h=MessageHeaderAccessor.getAccessor(message,StompHeaderAccessor.class);
                if(h==null||h.getCommand()!=StompCommand.SUBSCRIBE||h.getReceipt()==null) return;
                var receipt=StompHeaderAccessor.create(StompCommand.RECEIPT);receipt.setSessionId(h.getSessionId());receipt.setReceiptId(h.getReceipt());
                outbound.getObject().send(MessageBuilder.createMessage(new byte[0],receipt.getMessageHeaders()));
            }
            @Override public Message<?> preSend(Message<?> message,MessageChannel channel) {
                var h=MessageHeaderAccessor.getAccessor(message,StompHeaderAccessor.class);if(h==null) throw ApiException.unauthorized();
                if(h.getCommand()==StompCommand.CONNECT) {
                    try { var v=verifier.token(h.getFirstNativeHeader("Authorization"));var p=new SocketPrincipal(v.principal(),v.expiresAt());sockets.register(h.getSessionId(),p);h.setUser(p); }
                    finally { h.removeNativeHeader("Authorization"); }
                    return message;
                }
                if(h.getCommand()==StompCommand.DISCONNECT) return message;
                var p=sockets.require(h.getSessionId());h.setUser(p);sockets.touch(h.getSessionId());
                if(h.getMessageType()==SimpMessageType.HEARTBEAT||h.getCommand()==StompCommand.UNSUBSCRIBE) return message;
                String destination=h.getDestination();
                if(h.getCommand()==StompCommand.SUBSCRIBE) {
                    if(!Set.of("/user/queue/events","/user/queue/errors").contains(destination)) throw ApiException.unauthorized();
                } else if(h.getCommand()==StompCommand.SEND) {
                    limits.rate("stomp-send",p.auth().userId().toString(),180,60);
                    if(destination==null||!destination.matches("/app/chat/rooms/[0-9a-f-]{36}/(messages|read)")) throw ApiException.unauthorized();
                    // require() above already checked JWT expiry, current account/version and Redis family.
                    if(!chat.canAccess(p.auth().userId(),UUID.fromString(destination.split("/")[4]))) throw ApiException.missing();
                } else throw ApiException.unauthorized();
                return message;
            }
        });
    }
    @Override public void configureClientOutboundChannel(ChannelRegistration registration) {
        registration.interceptors(new ChannelInterceptor() {
            @Override public Message<?> preSend(Message<?> message,MessageChannel channel) {
                var h=SimpMessageHeaderAccessor.wrap(message);
                if(h.getMessageType()!=SimpMessageType.MESSAGE) return message;
                try { var p=sockets.require(h.getSessionId());Object room=h.getHeader("tutorRoomId");if(room!=null&&!chat.canAccess(p.auth().userId(),UUID.fromString(room.toString()))) throw ApiException.missing();Object ai=h.getHeader("tutorAiSessionId");if(ai!=null&&!aiScope.visible(p.auth().userId(),UUID.fromString(ai.toString()))) return null;Object job=h.getHeader("tutorAiJobId");if(job!=null&&!aiJobs.getObject().previewAllowed(p.auth().userId(),UUID.fromString(job.toString()),((Number)h.getHeader("tutorAiAttempt")).longValue(),((Number)h.getHeader("tutorAiFence")).longValue(),((Number)h.getHeader("tutorAiGeneration")).longValue())) return null;return message; }
                catch(Exception e) { sockets.close(h.getSessionId());return null; }
            }
        });
    }
}
