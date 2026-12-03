package com.tutorservice.rag.web;
import com.tutorservice.common.web.ApiErrors;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
@Component @Order(Ordered.HIGHEST_PRECEDENCE+10)
public class RagUploadLimitFilter extends OncePerRequestFilter {
 @Override protected boolean shouldNotFilter(HttpServletRequest r){return !r.getMethod().equals("POST")||!r.getRequestURI().startsWith("/api/v1/learning/documents");}
 @Override protected void doFilterInternal(HttpServletRequest q,HttpServletResponse s,FilterChain chain)throws IOException,ServletException{
  byte[] body=q.getInputStream().readNBytes(180001);if(body.length>180000){ApiErrors.write(s,413,"DOCUMENT_TOO_LARGE");return;}
  chain.doFilter(new HttpServletRequestWrapper(q){
   @Override public ServletInputStream getInputStream(){var in=new ByteArrayInputStream(body);return new ServletInputStream(){public int read(){return in.read();}public int read(byte[] b,int o,int l){return in.read(b,o,l);}public boolean isReady(){return true;}public boolean isFinished(){return in.available()==0;}public void setReadListener(ReadListener l){throw new UnsupportedOperationException();}};}
   @Override public BufferedReader getReader(){return new BufferedReader(new InputStreamReader(getInputStream(),StandardCharsets.UTF_8));}
  },s);
 }
}
