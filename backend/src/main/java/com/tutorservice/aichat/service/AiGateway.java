package com.tutorservice.aichat.service;

import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.*;
import com.tutorservice.aichat.dto.AiDtos.Input;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.service.MemberService;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class AiGateway {
    private final String base;private final byte[] key;private final JsonMapper json;
    private final HttpClient client=HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(3)).build();
    public AiGateway(@Value("${AI_SERVICE_URL:http://ai-service:8000}") String base,@Value("${AI_SERVICE_JWT_KEY}") String hex,JsonMapper json) { this.base=base;this.key=HexFormat.of().parseHex(hex);this.json=json;if(key.length<32) throw new IllegalArgumentException("Internal key invalid"); }
    public String generate(Input input) {
        try {
            String body=json.writeValueAsString(input);Instant now=Instant.now();
            var claims=new JWTClaimsSet.Builder().issuer("tutor-spring").audience("tutor-ai").subject("tutor-backend").jwtID(UUID.randomUUID().toString()).issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(now.plusSeconds(30))).claim("scope","tutor:generate").claim("bodyHash",MemberService.sha256(body)).build();
            var jwt=new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.HS256).type(JOSEObjectType.JWT).build(),claims);jwt.sign(new MACSigner(key));
            var request=HttpRequest.newBuilder(URI.create(base+"/internal/v1/ai/tutor")).timeout(Duration.ofSeconds(95)).header("Content-Type","application/json").header("Authorization","Bearer "+jwt.serialize()).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            var response=client.send(request,HttpResponse.BodyHandlers.ofString());
            if(response.statusCode()!=200||response.body().length()>16000) throw ApiException.unavailable();
            var result=json.readTree(response.body());
            if(!input.turnId().toString().equals(result.path("turnId").asString())||input.fence()!=result.path("fence").asLong()) throw ApiException.unavailable();
            return AiService.answer(result.path("answer").asString());
        } catch(InterruptedException e) { Thread.currentThread().interrupt();throw ApiException.unavailable(); }
        catch(Exception e) { throw ApiException.unavailable(); }
    }
    public Object memory(UUID job,boolean save,Object payload) {
        try {
            String body=json.writeValueAsString(payload);Instant now=Instant.now();
            var claims=new JWTClaimsSet.Builder().issuer("tutor-spring").audience("tutor-ai").subject("tutor-backend").jwtID(UUID.randomUUID().toString()).issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(now.plusSeconds(30))).claim("scope","tutor:memory").claim("bodyHash",MemberService.sha256(body)).build();
            var jwt=new SignedJWT(new JWSHeader(JWSAlgorithm.HS256),claims);jwt.sign(new MACSigner(key));
            var request=HttpRequest.newBuilder(URI.create(base+"/internal/v1/ai/memory/"+job+(save?"/save":"/load"))).timeout(Duration.ofSeconds(12)).header("Content-Type","application/json").header("Authorization","Bearer "+jwt.serialize()).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            var response=client.send(request,HttpResponse.BodyHandlers.ofString());
            if(response.statusCode()==409)throw new ApiException(409,"CHECKPOINT_CONFLICT","작업의 현재 상태를 확인해 주세요.");
            if(response.statusCode()==413)throw new ApiException(413,"CONTEXT_LIMIT","질문이 너무 깁니다. 나누어 입력해 주세요.");
            if(response.statusCode()!=200||response.body().length()>16000)throw ApiException.unavailable();
            return json.readValue(response.body(),Map.class);
        } catch(ApiException e){throw e;} catch(InterruptedException e){Thread.currentThread().interrupt();throw ApiException.unavailable();} catch(Exception e){throw ApiException.unavailable();}
    }
    public Map<String,Object> rag(String operation,Object payload) {
        if(!Set.of("parse","embed").contains(operation))throw ApiException.invalid();
        try {
            String body=json.writeValueAsString(payload);Instant now=Instant.now();
            var claims=new JWTClaimsSet.Builder().issuer("tutor-spring").audience("tutor-ai").subject("tutor-backend").jwtID(UUID.randomUUID().toString()).issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(now.plusSeconds(30))).claim("scope","tutor:rag").claim("bodyHash",MemberService.sha256(body)).build();
            var jwt=new SignedJWT(new JWSHeader(JWSAlgorithm.HS256),claims);jwt.sign(new MACSigner(key));
            var request=HttpRequest.newBuilder(URI.create(base+"/internal/v1/ai/rag/"+operation)).timeout(Duration.ofSeconds(55)).header("Content-Type","application/json").header("Authorization","Bearer "+jwt.serialize()).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            var response=client.send(request,HttpResponse.BodyHandlers.ofString());
            if(response.statusCode()==422)throw new ApiException(422,"INVALID_DOCUMENT","지원하지 않는 학습 자료입니다.");
            if(response.statusCode()!=200||response.body().length()>180000)throw ApiException.unavailable();
            return json.readValue(response.body(),Map.class);
        } catch(ApiException e){throw e;} catch(InterruptedException e){Thread.currentThread().interrupt();throw ApiException.unavailable();}catch(Exception e){throw ApiException.unavailable();}
    }
    public Map<String,Object> graph(String operation,Object payload) {
        if(!Set.of("schema","status","project","lookup","audit").contains(operation))throw ApiException.invalid();
        try {
            String body=json.writeValueAsString(payload);Instant now=Instant.now();
            var claims=new JWTClaimsSet.Builder().issuer("tutor-spring").audience("tutor-ai").subject("tutor-backend").jwtID(UUID.randomUUID().toString()).issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(now.plusSeconds(30))).claim("scope","tutor:graph").claim("bodyHash",MemberService.sha256(body)).build();
            var jwt=new SignedJWT(new JWSHeader(JWSAlgorithm.HS256),claims);jwt.sign(new MACSigner(key));
            var request=HttpRequest.newBuilder(URI.create(base+"/internal/v1/ai/graph/"+operation)).timeout(Duration.ofSeconds(operation.equals("schema")?55:6)).header("Content-Type","application/json").header("Authorization","Bearer "+jwt.serialize()).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            var response=client.send(request,HttpResponse.BodyHandlers.ofString());
            if(response.statusCode()!=200||response.body().length()>180000)throw ApiException.unavailable();
            return json.readValue(response.body(),Map.class);
        } catch(ApiException e){throw e;} catch(InterruptedException e){Thread.currentThread().interrupt();throw ApiException.unavailable();}catch(Exception e){throw ApiException.unavailable();}
    }
}
