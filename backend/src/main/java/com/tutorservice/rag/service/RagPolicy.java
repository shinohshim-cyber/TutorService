package com.tutorservice.rag.service;
import com.tutorservice.common.web.ApiException;
import java.nio.*;
import java.nio.charset.*;
import java.util.*;
public final class RagPolicy {
 private RagPolicy(){}
 public static final String PROFILE="bge-m3-79076464-1024-byte500-80-v1";
 public static final String DIGEST="7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab";
 public static byte[] upload(String filename,String type,String base64){
  if(filename==null||filename.getBytes(StandardCharsets.UTF_8).length>100||filename.contains("/")||filename.contains("\\")||filename.chars().anyMatch(c->c<32)||!Set.of("text/plain","application/pdf").contains(type))throw ApiException.invalid();
  if(!filename.toLowerCase(Locale.ROOT).endsWith(type.equals("text/plain")?".txt":".pdf"))throw ApiException.invalid();
  byte[] raw;try{raw=Base64.getDecoder().decode(base64);}catch(IllegalArgumentException e){throw ApiException.invalid();}
  if(raw.length==0||raw.length>131072)throw new ApiException(413,"DOCUMENT_TOO_LARGE","자료는128KiB 이하로 올려 주세요.");
  boolean pdf=raw.length>=5&&new String(raw,0,5,StandardCharsets.US_ASCII).equals("%PDF-");
  if(pdf!=type.equals("application/pdf"))throw ApiException.invalid();
  if(!pdf)try{StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(raw));}catch(CharacterCodingException e){throw ApiException.invalid();}
  return raw;
 }
 public static String vector(Object value){
  if(!(value instanceof List<?> values)||values.size()!=1024)throw ApiException.unavailable();
  double norm=0;var numbers=new ArrayList<String>();
  for(Object v:values){if(!(v instanceof Number n)||!Double.isFinite(n.doubleValue()))throw ApiException.unavailable();double d=n.doubleValue();norm+=d*d;numbers.add(Double.toString(d));}
  if(!Double.isFinite(norm)||norm<1e-12)throw ApiException.unavailable();return "["+String.join(",",numbers)+"]";
 }
}
