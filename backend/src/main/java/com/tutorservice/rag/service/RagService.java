package com.tutorservice.rag.service;
import com.tutorservice.rag.repository.RagRepository;
import com.tutorservice.rag.dto.RagDtos.*;
import com.tutorservice.aichat.repository.*;
import com.tutorservice.aichat.service.AiGateway;
import com.tutorservice.common.web.*;
import com.tutorservice.identity.security.*;
import com.tutorservice.memory.repository.LongMemoryRepository;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Timestamp;
import java.util.*;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
@Service
public class RagService {
 private final RagRepository r;private final AiRepository originals;private final AiJobRepository jobs;private final LongMemoryRepository memories;private final AuthVerifier auth;private final AiGateway gateway;private final TransactionTemplate tx;
 public RagService(RagRepository r,AiRepository originals,AiJobRepository jobs,LongMemoryRepository memories,AuthVerifier auth,AiGateway gateway,PlatformTransactionManager manager){this.r=r;this.originals=originals;this.jobs=jobs;this.memories=memories;this.auth=auth;this.gateway=gateway;tx=new TransactionTemplate(manager);}
 private void actor(AuthPrincipal a,boolean lock){originals.student(a,lock);auth.current(a);}
 private static ApiException conflict(){return new ApiException(409,"DOCUMENT_CONFLICT","자료가 변경되었습니다. 새로고침해 주세요.");}
 private static String hash(byte[] raw){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(raw));}catch(Exception e){throw new IllegalStateException();}}
 private Map<String,Object> view(Map<String,Object> d,UUID user){var out=new LinkedHashMap<String,Object>();for(String key:List.of("id","filename","revision","status","profile"))out.put(key,d.get(key));out.put("owned",user.equals(d.get("owner_id")));out.put("errorCode",d.get("error_code"));out.put("updatedAt",((Timestamp)d.get("updated_at")).toInstant().toString());if(user.equals(d.get("owner_id")))out.put("grants",r.grants((UUID)d.get("id")).stream().map(g->Map.of("studentId",g.get("student_id"),"active",g.get("active"))).toList());return out;}
 public Object upload(AuthPrincipal a,Upload input){byte[] raw=RagPolicy.upload(input.filename(),input.mediaType(),input.contentBase64());String digest=hash(raw);return tx.execute(t->{r.mutationLock();actor(a,true);memories.control(a.userId());var old=r.existing(a.userId(),input.clientDocumentId());if(!old.isEmpty()){var d=old.getFirst();if(!d.get("status").equals("DELETED")&&d.get("checksum").equals(digest)&&d.get("filename").equals(input.filename())&&d.get("media_type").equals(input.mediaType()))return view(d,a.userId());throw conflict();}if(r.count(a.userId())>=30)throw new ApiException(409,"DOCUMENT_LIMIT","자료는30개까지 보관할 수 있습니다.");UUID id=UUID.randomUUID();r.add(id,a.userId(),input.clientDocumentId(),input.filename(),input.mediaType(),digest,raw);return view(r.document(id,false),a.userId());});}
 public Object list(AuthPrincipal a,String cursor,int limit){return tx.execute(t->{actor(a,true);PageResult.limit(limit);return PageResult.of(r.list(a.userId(),cursor==null?null:PageResult.cursor(cursor),limit),limit,d->(UUID)d.get("id"),d->view(d,a.userId()));});}
 private List<UUID> lockAffected(UUID doc,UUID extra){r.mutationLock();var users=new TreeSet<UUID>(Comparator.comparing(UUID::toString));users.addAll(r.affected(doc));if(extra!=null)users.add(extra);for(UUID u:users)r.user(u);for(UUID u:users)memories.control(u);return new ArrayList<>(users);}
 private Map<String,Object> owned(AuthPrincipal a,UUID doc){actor(a,false);var d=r.document(doc,true);if(!a.userId().equals(d.get("owner_id")))throw ApiException.missing();return d;}
 private void changed(List<UUID> users){for(UUID u:users){memories.bump(u,null);jobs.invalidateStudentContext(u);}}
 private static void version(Map<String,Object> d,long revision){if(d.get("status").equals("DELETED")||((Number)d.get("revision")).longValue()!=revision)throw conflict();}
 public Object replace(AuthPrincipal a,UUID doc,Replace input){byte[] raw=RagPolicy.upload(input.filename(),input.mediaType(),input.contentBase64());return tx.execute(t->{var users=lockAffected(doc,null);var d=owned(a,doc);version(d,input.revision());r.replace(doc,input.filename(),input.mediaType(),hash(raw),raw);changed(users);return view(r.document(doc,false),a.userId());});}
 public Object reindex(AuthPrincipal a,UUID doc,Version input){return tx.execute(t->{var users=lockAffected(doc,null);var d=owned(a,doc);version(d,input.revision());r.replace(doc,(String)d.get("filename"),(String)d.get("media_type"),(String)d.get("checksum"),(byte[])d.get("raw"));changed(users);return view(r.document(doc,false),a.userId());});}
 public Object delete(AuthPrincipal a,UUID doc,Version input){return tx.execute(t->{var users=lockAffected(doc,null);var d=owned(a,doc);if(!d.get("status").equals("DELETED")){version(d,input.revision());r.delete(doc);changed(users);}return Map.of("status","DELETED");});}
 public Object grant(AuthPrincipal a,UUID doc,UUID target,boolean active){return tx.execute(t->{var users=lockAffected(doc,target);var d=owned(a,doc);if(d.get("status").equals("DELETED")||target.equals(a.userId())||(active&&!r.activeStudent(target)))throw ApiException.missing();boolean old=r.grants(doc).stream().anyMatch(g->g.get("student_id").equals(target)&&Boolean.TRUE.equals(g.get("active")));if(old!=active){r.grant(doc,target,active);changed(users);}return view(r.document(doc,false),a.userId());});}
 public Object chunk(AuthPrincipal a,UUID doc,long revision,int ordinal){return tx.execute(t->{actor(a,true);if(!r.access(doc,a.userId()))throw ApiException.missing();var d=r.document(doc,false);if(!d.get("status").equals("READY")||((Number)d.get("revision")).longValue()!=revision)throw ApiException.missing();return r.chunks(doc,revision,false).stream().filter(c->((Number)c.get("ordinal")).intValue()==ordinal).map(this::quote).findFirst().orElseThrow(ApiException::missing);});}
 private Map<String,Object> quote(Map<String,Object> c){return Map.of("id",c.get("id"),"documentId",c.get("document_id"),"revision",c.get("revision"),"ordinal",c.get("ordinal"),"page",c.get("page"),"title",c.getOrDefault("filename",c.get("heading")),"body",c.get("body"));}
 public String embedding(UUID user,String question){if(!r.ready(user))return null;var answer=gateway.rag("embed",Map.of("texts",List.of(question)));profile(answer);return RagPolicy.vector(((List<?>)answer.get("vectors")).getFirst());}
 private static void profile(Map<String,Object> answer){if(!RagPolicy.PROFILE.equals(answer.get("profile"))||!RagPolicy.DIGEST.equals(answer.get("digest")))throw ApiException.unavailable();}
 public List<Map<String,Object>> select(UUID user,String vector){return vector==null?List.of():r.search(user,vector);}
 public Object search(AuthPrincipal a,String question){actor(a,false);if(question.isBlank()||question.getBytes(StandardCharsets.UTF_8).length>1600)throw ApiException.invalid();String vector=embedding(a.userId(),question);return tx.execute(t->{actor(a,true);return Map.of("items",select(a.userId(),vector).stream().map(c->{var out=new LinkedHashMap<>(quote(c));out.put("score",c.get("score"));return out;}).toList(),"mode","EXACT_COSINE","profile",RagPolicy.PROFILE);});}
 public List<Map<String,Object>> forJob(UUID user,UUID job,int attempt,long fence,String vector,boolean save){if(!save)r.bind(job,attempt,fence,select(user,vector));return r.bound(job,attempt,fence,save).stream().map(this::quote).toList();}
 public void presented(UUID job,int attempt,long fence,Object payload){if(!(payload instanceof Map<?,?> data)||!(data.get("rag") instanceof List<?> rows))throw ApiException.unavailable();var ids=new HashSet<String>();for(Object row:rows)ids.add(((Map<?,?>)row).get("id").toString());var allowed=r.bound(job,attempt,fence,false).stream().map(c->c.get("id").toString()).collect(java.util.stream.Collectors.toSet());if(!allowed.containsAll(ids))throw ApiException.unavailable();r.presented(job,attempt,fence,ids);}
 private static final Pattern LABEL=Pattern.compile("\\[자료(\\d+)\\]");
 public void validateCitations(UUID job,int attempt,long fence,String answer){int count=r.bound(job,attempt,fence,true).size();var matcher=LABEL.matcher(answer);while(matcher.find()){int label;try{label=Integer.parseInt(matcher.group(1));}catch(NumberFormatException e){throw ApiException.invalid();}if(label<1||label>count)throw new ApiException(409,"INVALID_CITATION","자료 인용을 확인해 주세요.");}}
 public Object sources(AuthPrincipal a,UUID job){return tx.execute(t->{actor(a,true);var j=jobs.get(job,false);if(!jobs.visible(a.userId(),j.sessionId())||!j.status().equals("SUCCEEDED"))throw ApiException.missing();return Map.of("items",r.bound(job,j.attempt(),j.fence(),true).stream().filter(c->r.access((UUID)c.get("document_id"),a.userId())&&r.document((UUID)c.get("document_id"),false).get("status").equals("READY")&&r.document((UUID)c.get("document_id"),false).get("revision").equals(c.get("revision"))).map(c->{var out=new LinkedHashMap<>(quote(c));out.put("label","자료"+c.get("position"));return out;}).toList());});}
 private record Task(UUID id,UUID owner,long revision,long fence,String type,byte[] raw,List<Map<String,Object>> missing){}
 public void pump(){
  for(UUID id:r.inactive())tx.executeWithoutResult(t->{var users=lockAffected(id,null);var d=r.document(id,true);if(!r.activeStudent((UUID)d.get("owner_id"))&&!d.get("status").equals("DELETED")){r.delete(id);changed(users);}});
  Task task=null;
  for(UUID id:r.pending()){
   task=tx.execute(t->{r.mutationLock();var before=r.document(id,false);UUID owner=(UUID)before.get("owner_id");r.user(owner);memories.control(owner);var d=r.document(id,true);if(((Timestamp)d.get("available_at")).toInstant().isAfter(r.now())||!r.activeStudent(owner)||!Set.of("UPLOADED","PROCESSING").contains(d.get("status"))||(d.get("lease_until")!=null&&((Timestamp)d.get("lease_until")).toInstant().isAfter(r.now())))return null;
    if(((Number)d.get("attempt")).intValue()>=3||!((Timestamp)d.get("deadline_at")).toInstant().isAfter(r.now())){r.fail(id,true,"LIMIT_EXCEEDED");return null;}r.start(id);d=r.document(id,false);return new Task(id,owner,((Number)d.get("revision")).longValue(),((Number)d.get("fence")).longValue(),(String)d.get("media_type"),(byte[])d.get("raw"),r.chunks(id,((Number)d.get("revision")).longValue(),true));});
   if(task!=null)break;
  }
  if(task==null)return;Task work=task;
  try{
   boolean parse=r.chunks(work.id,work.revision,false).isEmpty();
   Map<String,Object> result=parse?gateway.rag("parse",Map.of("mediaType",work.type,"contentBase64",Base64.getEncoder().encodeToString(work.raw))):gateway.rag("embed",Map.of("texts",work.missing.stream().map(c->c.get("body")).toList()));
   tx.executeWithoutResult(t->{r.mutationLock();r.user(work.owner);memories.control(work.owner);var d=r.document(work.id,true);if(!r.activeStudent(work.owner)||!r.live(d,work.revision,work.fence))return;if(parse)r.parsed(work.id,work.revision,(List<Map<String,Object>>)result.get("chunks"));else{profile(result);r.embedded(work.missing,(List<?>)result.get("vectors"));}r.progress(work.id);});
  }catch(Exception error){tx.executeWithoutResult(t->{r.mutationLock();r.user(work.owner);memories.control(work.owner);var d=r.document(work.id,true);if(!r.live(d,work.revision,work.fence))return;boolean invalid=error instanceof ApiException api&&api.status==422;r.fail(work.id,invalid||((Number)d.get("attempt")).intValue()>=3,invalid?"INVALID_DOCUMENT":"DEPENDENCY_UNAVAILABLE");});}
 }
}
