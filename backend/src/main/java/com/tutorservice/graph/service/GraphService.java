package com.tutorservice.graph.service;
import com.tutorservice.graph.repository.GraphRepository;
import com.tutorservice.graph.dto.GraphDtos.*;
import com.tutorservice.aichat.repository.AiRepository;
import com.tutorservice.aichat.service.AiGateway;
import com.tutorservice.common.web.ApiException;
import com.tutorservice.identity.security.*;
import com.tutorservice.memory.repository.LongMemoryRepository;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
@Service
public class GraphService {
 private final GraphRepository r;private final LongMemoryRepository memories;private final AiRepository originals;private final AuthVerifier auth;private final AiGateway gateway;private final TransactionTemplate tx;
 private long probeAt=0;
 public GraphService(GraphRepository r,LongMemoryRepository memories,AiRepository originals,AuthVerifier auth,AiGateway gateway,PlatformTransactionManager manager){this.r=r;this.memories=memories;this.originals=originals;this.auth=auth;this.gateway=gateway;tx=new TransactionTemplate(manager);}
 private void actor(AuthPrincipal a){originals.student(a,true);auth.current(a);memories.control(a.userId());}
 private void user(UUID id){var u=r.user(id,true);if(u!=null)memories.control(id);}
 private Map<String,Object> lock(String key){var before=r.scope(key,false);if(before==null)return null;UUID id=(UUID)before.get("entity_id");String kind=before.get("kind").toString();if(kind.equals("STUDENT"))user(id);else if(kind.equals("DOCUMENT")){var d=r.document(id,false);if(d!=null){user((UUID)d.get("owner_id"));r.document(id,true);}}return r.scope(key,true);}
 private static boolean active(Map<String,Object> u){return u!=null&&u.get("status").equals("ACTIVE")&&u.get("role").equals("STUDENT");}
 private static long number(Object n){return ((Number)n).longValue();}
 private static String key(String kind,UUID id){return kind+":"+id;}
 public Catalog catalog(AuthPrincipal a){
  return tx.execute(t->{
   actor(a);
   var concepts=r.concepts().stream().map(c->new Concept((String)c.get("id"),(String)c.get("label"),
       ((List<?>)c.get("aliases")).stream().map(String.class::cast).toList())).toList();
   var edges=r.edges().stream().map(e->new Prerequisite((String)e.get("before"),(String)e.get("after"))).toList();
   return new Catalog(GraphPolicy.CATALOG,concepts,edges,"자체 작성 초기 학습 개념 카탈로그");
  });
 }
 public Observations observations(AuthPrincipal a){
  return tx.execute(t->{
   actor(a);var concepts=r.concepts();var labels=new HashMap<String,String>();
   concepts.forEach(c->labels.put(c.get("id").toString(),c.get("label").toString()));
   var items=r.observations(a.userId()).stream().map(o->new Observation((UUID)o.get("id"),(UUID)o.get("memory_id"),
       o.get("concept_id").toString(),labels.get(o.get("concept_id").toString()),"SELF_REPORTED_DIFFICULTY",
       ((Number)o.get("confidence")).doubleValue(),((Timestamp)o.get("expires_at")).toInstant().toString(),
       ((Number)o.get("source_revision")).longValue())).toList();
   return new Observations(items);
  });
 }
 public record Lookup(Map<String,Object> catalog,Map<String,Object> student,List<Map<String,Object>> documents,List<Map<String,Object>> observations,Map<String,Object> remote,String reason,List<String> seeds){}
 private static Lookup unavailable(String reason){return new Lookup(null,null,List.of(),List.of(),Map.of(),reason,List.of());}
 public Lookup lookup(UUID user,String question){
  record Input(Map<String,Object> catalog,Map<String,Object> student,List<Map<String,Object>> documents,List<Map<String,Object>> observations,List<String> seeds,double now){}
  Input input=tx.execute(t->{var u=r.user(user,true);if(!active(u))throw ApiException.unauthorized();memories.control(user);var concepts=r.concepts();var obs=r.observations(user);List<String> seeds=GraphPolicy.seeds(question,concepts);if(seeds.isEmpty())seeds=obs.stream().map(o->o.get("concept_id").toString()).distinct().limit(3).toList();return new Input(r.scope("CATALOG:"+GraphPolicy.CATALOG,false),r.scope(key("STUDENT",user),false),r.allowedDocuments(user),obs,seeds,r.now().toEpochMilli()/1000.0);});
  if(input.seeds.isEmpty())return unavailable("NO_SEED");if(!r.posted(input.catalog)||!r.posted(input.student))return unavailable("PROJECTION_PENDING");
  try{var remote=gateway.graph("lookup",Map.of("studentId",user,"seeds",input.seeds,"documentIds",input.documents.stream().filter(r::posted).map(d->d.get("id")).toList(),"observationIds",input.observations.stream().map(o->o.get("id")).toList(),"now",input.now));if(!Boolean.TRUE.equals(remote.get("ready")))return unavailable("GRAPH_NOT_READY");return new Lookup(input.catalog,input.student,input.documents,input.observations,remote,"NONE",input.seeds);}catch(ApiException e){return unavailable("GRAPH_UNAVAILABLE");}
 }
 public record Selection(List<Map<String,Object>> chunks,List<Map<String,Object>> path,List<Map<String,Object>> observations,String mode,String reason){}
 private static Selection fallback(String reason){return new Selection(List.of(),List.of(),List.of(),"VECTOR_ONLY",reason);}
 private static List<Map<String,Object>> list(Map<String,Object> data,String key){return data.get(key) instanceof List<?> rows?(List<Map<String,Object>>)rows:List.of();}
 private boolean remoteScope(Map<String,Object> expected,Map<String,Object> remote){return expected!=null&&remote!=null&&remote.get("version") instanceof Number&&remote.get("token") instanceof String&&expected.get("scope_key").equals(remote.get("key"))&&number(expected.get("desired_version"))==number(remote.get("version"))&&expected.get("source_token").toString().equals(remote.get("token"));}
 public Selection validate(UUID user,Lookup lookup){
  if(lookup==null||!lookup.reason.equals("NONE"))return fallback(lookup==null?"VECTOR_REQUESTED":lookup.reason);
  if(!r.same(lookup.catalog)||!r.same(lookup.student))return fallback("PROJECTION_CHANGED");
  var scopes=new HashMap<String,Map<String,Object>>();for(var s:list(lookup.remote,"scopes")){if(!(s.get("key") instanceof String))return fallback("INVALID_GRAPH_SOURCE");scopes.put(s.get("key").toString(),s);}
  if(!remoteScope(lookup.catalog,scopes.get(lookup.catalog.get("scope_key")))||!remoteScope(lookup.student,scopes.get(lookup.student.get("scope_key"))))return fallback("PROJECTION_MISMATCH");
  var conceptMap=new HashMap<String,Map<String,Object>>();r.concepts().forEach(c->conceptMap.put(c.get("id").toString(),c));
  var allowedObs=new HashMap<String,Map<String,Object>>();for(var o:lookup.observations){var current=r.observation((UUID)o.get("id"),user);if(current==null||!current.get("source_revision").equals(o.get("source_revision")))return fallback("INVALID_GRAPH_SOURCE");allowedObs.put(o.get("id").toString(),o);}var validObs=new ArrayList<Map<String,Object>>();
  for(var o:list(lookup.remote,"observations")){String id=String.valueOf(o.get("id"));var current=allowedObs.get(id);if(current==null||!current.get("concept_id").equals(o.get("conceptId")))return fallback("INVALID_GRAPH_SOURCE");var valid=r.observation(UUID.fromString(id),user);if(valid!=null&&valid.get("source_revision").equals(current.get("source_revision")))validObs.add(valid);}
  // Neo4j is a disposable projection: also verify the path against canonical PG edges.
  var depths=new HashMap<String,Integer>();for(String seed:lookup.seeds)depths.put(seed,0);
  for(int depth=1;depth<=2;depth++){var next=new HashMap<>(depths);for(var edge:r.edges()){String before=edge.get("before").toString(),after=edge.get("after").toString();if(depths.containsKey(after))next.merge(before,depths.get(after)+1,Math::min);}depths=next;}
  var path=new ArrayList<Map<String,Object>>();var pathIds=new HashSet<String>();
  for(var p:list(lookup.remote,"paths")){String id=String.valueOf(p.get("id"));if(!conceptMap.containsKey(id)||!(p.get("depth") instanceof Number)||number(p.get("depth"))<0||number(p.get("depth"))>2||!depths.containsKey(id)||depths.get(id).longValue()!=number(p.get("depth")))return fallback("INVALID_GRAPH_SOURCE");if(!pathIds.add(id))continue;var obs=validObs.stream().filter(o->o.get("concept_id").equals(id)).findFirst();path.add(Map.of("id",id,"label",conceptMap.get(id).get("label"),"depth",number(p.get("depth")),"selfReportedDifficulty",obs.isPresent(),"confidence",obs.map(o->((Number)o.get("confidence")).doubleValue()).orElse(0.0)));}
  path.sort(Comparator.<Map<String,Object>>comparingLong(p->number(p.get("depth"))).reversed().thenComparing(p->p.get("id").toString()));
  var allowedDocs=new HashMap<String,Map<String,Object>>();lookup.documents.forEach(d->allowedDocs.put(d.get("id").toString(),d));var chunks=new LinkedHashMap<String,Map<String,Object>>();
  if(list(lookup.remote,"items").size()>50)return fallback("INVALID_GRAPH_SOURCE");
  for(var c:list(lookup.remote,"items")){try{String doc=c.get("documentId").toString();var expected=allowedDocs.get(doc);if(expected==null||!r.same(expected)||!pathIds.contains(c.get("conceptId")))continue;var remote=Map.<String,Object>of("key",c.get("scopeKey"),"version",c.get("version"),"token",c.get("token"));if(!remoteScope(expected,remote))continue;for(var row:r.material(user,UUID.fromString(c.get("id").toString()),number(c.get("revision"))))if(row.get("document_id").toString().equals(doc)&&GraphPolicy.seeds(row.get("body").toString(),new ArrayList<>(conceptMap.values())).contains(c.get("conceptId")))chunks.putIfAbsent(row.get("id").toString(),row);}catch(IllegalArgumentException|NullPointerException|ClassCastException e){return fallback("INVALID_GRAPH_SOURCE");}}
  return path.isEmpty()?fallback("NO_GRAPH_MATCH"):new Selection(new ArrayList<>(chunks.values()),path.stream().limit(5).toList(),validObs,"HYBRID_GRAPH_VECTOR","NONE");
 }
 public void bind(UUID job,int attempt,long fence,Selection selection){r.bind(job,attempt,fence,selection.mode,selection.reason,selection.path,selection.observations);}
 public List<Map<String,Object>> context(UUID job,int attempt,long fence,boolean presented){return r.context(job,attempt,fence,presented);}
 public void presented(UUID job,int attempt,long fence,Map<?,?> data){var selected=data.get("graph") instanceof List<?> l?l:List.of();var allowed=r.context(job,attempt,fence,false).stream().map(p->p.get("id").toString()).collect(java.util.stream.Collectors.toSet());for(Object row:selected)if(!(row instanceof Map<?,?> p)||!allowed.contains(String.valueOf(p.get("id"))))throw ApiException.unavailable();r.presented(job,attempt,fence,selected);}
 private Map<String,Object> payload(Map<String,Object> scope){String kind=scope.get("kind").toString();UUID id=(UUID)scope.get("entity_id");var data=new LinkedHashMap<String,Object>();data.put("kind",kind);if(id!=null)data.put("entityId",id);data.put("version",scope.get("desired_version"));data.put("token",scope.get("source_token"));var concepts=r.concepts();
  if(kind.equals("CATALOG")){var edges=r.edges();GraphPolicy.validate(concepts,edges);data.put("active",true);data.put("concepts",concepts);data.put("edges",edges);}
  else if(kind.equals("DOCUMENT")){var d=r.document(id,false);boolean active=d!=null&&d.get("status").equals("READY")&&active(r.user((UUID)d.get("owner_id"),false))&&d.get("profile").equals("bge-m3-79076464-1024-byte500-80-v1");data.put("active",active);data.put("chunks",active?r.chunks(id).stream().map(c->Map.of("id",c.get("id"),"revision",c.get("revision"),"concepts",GraphPolicy.seeds(c.get("body").toString(),concepts))).toList():List.of());}
  else{boolean active=active(r.user(id,false));data.put("active",active);if(active)r.refreshObservations(id,concepts);data.put("observations",active?r.observations(id).stream().map(o->Map.of("id",o.get("id"),"memoryId",o.get("memory_id"),"conceptId",o.get("concept_id"),"sourceRevision",o.get("source_revision"),"confidence",o.get("confidence"),"expiresAt",((Timestamp)o.get("expires_at")).toInstant().toEpochMilli()/1000.0)).toList():List.of());}
  return data;
 }
 private record Claim(String key,UUID lease,long version,Map<String,Object> payload){}
 public void pump(){
  if(System.currentTimeMillis()-probeAt>3000){
   var status=gateway.graph("status",Map.of());probeAt=System.currentTimeMillis();if(!Boolean.TRUE.equals(status.get("ready")))return;
   UUID store=UUID.fromString(status.get("storeId").toString());if(!store.equals(r.store())){r.store(store);for(String key:r.keys())tx.executeWithoutResult(t->{if(lock(key)!=null)r.mark(key);});}
   else{var keys=r.auditKeys();var actual=list(gateway.graph("audit",Map.of("keys",keys)),"items");var remote=new HashMap<String,Map<String,Object>>();actual.forEach(s->remote.put(s.get("key").toString(),s));for(String key:keys){var s=r.scope(key,false);var a=remote.get(key);if(s!=null&&!Boolean.TRUE.equals(s.get("dirty"))&&(a==null||number(a.get("version"))<number(s.get("posted_version"))))tx.executeWithoutResult(t->{if(lock(key)!=null)r.replay(key);});}}
  }
  for(UUID user:r.expiredUsers())tx.executeWithoutResult(t->{user(user);r.expire(user);});
  Claim claim=null;
  for(String key:r.pending()){
   claim=tx.execute(t->{var s=lock(key);if(s==null||!Boolean.TRUE.equals(s.get("dirty"))||((Timestamp)s.get("available_at")).toInstant().isAfter(r.now())||s.get("lease_until")!=null&&((Timestamp)s.get("lease_until")).toInstant().isAfter(r.now()))return null;if(!s.get("kind").equals("CATALOG")&&!r.posted(r.scope("CATALOG:"+GraphPolicy.CATALOG,false)))return null;var payload=payload(s);return new Claim(key,r.claim(key),number(s.get("desired_version")),payload);});if(claim!=null)break;
  }
  if(claim==null)return;Claim work=claim;boolean accepted=false;
  try{accepted=Boolean.TRUE.equals(gateway.graph("project",work.payload).get("accepted"));}catch(ApiException ignored){}
  boolean ok=accepted;tx.executeWithoutResult(t->{if(lock(work.key)!=null)r.finish(work.key,work.lease,work.version,ok);});
 }
}
