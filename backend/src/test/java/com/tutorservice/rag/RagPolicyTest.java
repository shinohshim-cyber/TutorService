package com.tutorservice.rag;
import com.tutorservice.rag.service.RagPolicy;
import com.tutorservice.common.web.ApiException;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class RagPolicyTest {
 private String b64(String text){return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));}
 @Test void validatesTypePathUtf8AndActualDecodedLimit(){
  assertDoesNotThrow(()->RagPolicy.upload("분수.txt","text/plain",b64("분수 연습 자료")));
  assertThrows(ApiException.class,()->RagPolicy.upload("../file.txt","text/plain",b64("가")));
  assertThrows(ApiException.class,()->RagPolicy.upload("x.pdf","application/pdf",b64("plain")));
  assertThrows(ApiException.class,()->RagPolicy.upload("x.txt","text/plain",b64("%PDF-1.7")));
  assertThrows(ApiException.class,()->RagPolicy.upload("x.txt","text/plain",b64("a".repeat(131073))));
  assertThrows(ApiException.class,()->RagPolicy.upload("x.txt","text/plain",Base64.getEncoder().encodeToString(new byte[]{(byte)255})));
 }
 @Test void vectorsMustBe1024FiniteAndNonzero(){
  var v=new ArrayList<Double>(Collections.nCopies(1024,0.1));assertTrue(RagPolicy.vector(v).startsWith("["));
  assertThrows(ApiException.class,()->RagPolicy.vector(List.of(1,2)));
  v.set(1,Double.NaN);assertThrows(ApiException.class,()->RagPolicy.vector(v));
  assertThrows(ApiException.class,()->RagPolicy.vector(Collections.nCopies(1024,0)));
 }
}
