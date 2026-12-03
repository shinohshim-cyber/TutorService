package com.tutorservice.learning.service;
import com.tutorservice.learning.repository.OverviewRepository;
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
 public Object get(AuthPrincipal actor){return tx.execute(t->{students.student(actor,true);auth.current(actor);UUID user=actor.userId();return Map.of("generatedAt",repository.now(),"timezone","Asia/Seoul","sessions",repository.sessions(user),"jobs",repository.jobs(user),"activity",repository.activity(user),"memories",repository.memories(user),"documents",repository.documents(user),"observations",graph.observations(actor),"observationsPending",repository.observationPending(user),"catalog",graph.catalog(actor));});}
}
