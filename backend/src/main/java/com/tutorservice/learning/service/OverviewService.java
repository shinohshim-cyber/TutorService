package com.tutorservice.learning.service;
import com.tutorservice.learning.repository.OverviewRepository;
import com.tutorservice.learning.dto.LearningDtos.*;
import com.tutorservice.aichat.repository.AiRepository;
import com.tutorservice.graph.service.GraphService;
import com.tutorservice.identity.security.*;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
@Service
public class OverviewService {
 private final OverviewRepository repository;private final AiRepository students;private final AuthVerifier auth;private final GraphService graph;private final TransactionTemplate tx;
 public OverviewService(OverviewRepository repository,AiRepository students,AuthVerifier auth,GraphService graph,PlatformTransactionManager manager){this.repository=repository;this.students=students;this.auth=auth;this.graph=graph;tx=new TransactionTemplate(manager);}
 public Overview get(AuthPrincipal actor){
  return tx.execute(t->{
   students.student(actor,true);auth.current(actor);UUID user=actor.userId();
   String now=repository.now();var sessions=repository.sessions(user);
   var totals=new SessionTotals(number(sessions,"total"),number(sessions,"open"),number(sessions,"closed"));
   var jobs=repository.jobs(user).stream().map(r->new JobCount((String)r.get("status"),number(r,"count"))).toList();
   var activity=repository.activity(user).stream().map(r->new DailyActivity((String)r.get("date"),number(r,"questions"),number(r,"completed"))).toList();
   var memories=repository.memories(user).stream().map(r->new MemoryCount((String)r.get("type"),(String)r.get("status"),number(r,"count"))).toList();
   var documents=repository.documents(user).stream().map(r->new DocumentCount((Boolean)r.get("owned"),(String)r.get("status"),number(r,"count"))).toList();
   var observations=graph.observations(actor);boolean pending=repository.observationPending(user);var catalog=graph.catalog(actor);
   return new Overview(now,"Asia/Seoul",totals,jobs,activity,memories,documents,observations,pending,catalog);
  });
 }
 private static long number(Map<String,Object> row,String field){return ((Number)row.get(field)).longValue();}
}
