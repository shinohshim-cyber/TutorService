package com.tutorservice.graph.repository;
import java.sql.Timestamp;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import tools.jackson.databind.json.JsonMapper;
@Repository
public class GraphRepository {
 private final JdbcTemplate db;private final JsonMapper json;
 public GraphRepository(JdbcTemplate db,JsonMapper json){this.db=db;this.json=json;}
 public java.time.Instant now(){return db.queryForObject("SELECT clock_timestamp()",Timestamp.class).toInstant();}
 private List<Map<String,Object>> rows(String sql,Object...args){return db.queryForList(sql,args);}
 public List<Map<String,Object>> concepts(){return rows("SELECT id,label,aliases::text AS alias_json FROM rag.graph_concepts ORDER BY id").stream().map(row->{var c=new LinkedHashMap<>(row);c.remove("alias_json");c.put("aliases",json.readValue(row.get("alias_json").toString(),List.class));return (Map<String,Object>)c;}).toList();}
 public List<Map<String,Object>> edges(){return rows("SELECT before_id,after_id FROM rag.graph_prerequisites ORDER BY before_id,after_id").stream().map(e->Map.<String,Object>of("before",e.get("before_id"),"after",e.get("after_id"))).toList();}
 public Map<String,Object> user(UUID id,boolean lock){return rows("SELECT id,status,role FROM identity.users WHERE id=?"+(lock?" FOR UPDATE":""),id).stream().findFirst().orElse(null);}
 public Map<String,Object> document(UUID id,boolean lock){return rows("SELECT id,owner_id,status,revision,profile FROM rag.documents WHERE id=?"+(lock?" FOR UPDATE":""),id).stream().findFirst().orElse(null);}
 public Map<String,Object> scope(String key,boolean lock){return rows("SELECT * FROM rag.graph_scopes WHERE scope_key=?"+(lock?" FOR UPDATE":""),key).stream().findFirst().orElse(null);}
 public List<String> pending(){return db.queryForList("SELECT scope_key FROM rag.graph_scopes WHERE dirty AND available_at<=clock_timestamp() AND (lease_until IS NULL OR lease_until<=clock_timestamp()) ORDER BY CASE WHEN kind='CATALOG' THEN 0 ELSE 1 END,updated_at,scope_key LIMIT 20",String.class);}
 public List<String> keys(){return db.queryForList("SELECT scope_key FROM rag.graph_scopes ORDER BY scope_key",String.class);}
 public List<String> auditKeys(){String cursor=db.queryForObject("SELECT audit_cursor FROM rag.graph_state WHERE id=1",String.class);var keys=db.queryForList("SELECT scope_key FROM rag.graph_scopes WHERE (?::text IS NULL OR scope_key>?) ORDER BY scope_key LIMIT 20",String.class,cursor,cursor);db.update("UPDATE rag.graph_state SET audit_cursor=? WHERE id=1",keys.isEmpty()?null:keys.getLast());return keys;}
 public UUID store(){return db.queryForObject("SELECT store_id FROM rag.graph_state WHERE id=1",UUID.class);}
 public void store(UUID id){db.update("UPDATE rag.graph_state SET store_id=?,updated_at=clock_timestamp() WHERE id=1",id);}
 public void mark(String key){var s=scope(key,false);if(s!=null)db.queryForObject("SELECT rag.graph_mark(?,?)",Object.class,s.get("kind"),s.get("entity_id"));}
 public void replay(String key){db.update("UPDATE rag.graph_scopes SET dirty=true,available_at=clock_timestamp() WHERE scope_key=?",key);}
 public UUID claim(String key){UUID lease=UUID.randomUUID();db.update("UPDATE rag.graph_scopes SET lease_token=?,lease_until=clock_timestamp()+interval '30 seconds',attempt=attempt+1 WHERE scope_key=?",lease,key);return lease;}
 public void finish(String key,UUID lease,long version,boolean accepted){
  if(accepted)db.update("UPDATE rag.graph_scopes SET posted_version=greatest(posted_version,?),posted_at=clock_timestamp(),dirty=(desired_version<>?),lease_until=NULL,lease_token=NULL,attempt=0,last_error=NULL WHERE scope_key=? AND lease_token=?",version,version,key,lease);
  else db.update("UPDATE rag.graph_scopes SET lease_until=NULL,lease_token=NULL,last_error='GRAPH_UNAVAILABLE',available_at=clock_timestamp()+(least(60,power(2,least(attempt,6)))::int*interval '1 second') WHERE scope_key=? AND lease_token=?",key,lease);
 }
 public boolean posted(Map<String,Object> s){return s!=null&&!Boolean.TRUE.equals(s.get("dirty"))&&s.get("desired_version").equals(s.get("posted_version"));}
 public boolean same(Map<String,Object> expected){if(expected==null)return false;var s=scope(expected.get("scope_key").toString(),false);return posted(s)&&s.get("desired_version").equals(expected.get("desired_version"))&&s.get("source_token").equals(expected.get("source_token"));}
 public List<Map<String,Object>> chunks(UUID doc){return rows("SELECT id,body,revision FROM rag.chunks WHERE document_id=? ORDER BY ordinal LIMIT 100",doc);}
 public List<Map<String,Object>> weak(UUID user){return rows("SELECT m.* FROM memory.memories m JOIN identity.users u ON u.id=m.student_id WHERE m.student_id=? AND u.status='ACTIVE' AND m.type='WEAKNESS' AND m.status='ACTIVE' AND m.value IS NOT NULL AND m.expires_at>clock_timestamp() AND (m.manual OR memory.source_valid(m.id)) ORDER BY m.id LIMIT 50",user);}
 public void refreshObservations(UUID user,List<Map<String,Object>> concepts){
  db.update("UPDATE rag.graph_observations SET active=false WHERE student_id=?",user);
  for(var m:weak(user)){var matches=com.tutorservice.graph.service.GraphPolicy.seeds(m.get("value").toString(),concepts);if(matches.isEmpty())continue;
   db.update("INSERT INTO rag.graph_observations(id,memory_id,student_id,concept_id,source_revision,confidence,expires_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(memory_id,concept_id) DO UPDATE SET source_revision=EXCLUDED.source_revision,confidence=EXCLUDED.confidence,expires_at=EXCLUDED.expires_at,active=true",UUID.randomUUID(),m.get("id"),user,matches.getFirst(),m.get("revision"),m.get("confidence"),m.get("expires_at"));
  }
 }
 public List<Map<String,Object>> observations(UUID user){return rows("SELECT * FROM rag.graph_observations WHERE student_id=? AND rag.observation_valid(id,?) ORDER BY id LIMIT 50",user,user);}
 public Map<String,Object> observation(UUID id,UUID user){return rows("SELECT * FROM rag.graph_observations WHERE id=? AND student_id=? AND rag.observation_valid(id,?)",id,user,user).stream().findFirst().orElse(null);}
 public List<UUID> expiredUsers(){return db.queryForList("SELECT DISTINCT student_id FROM rag.graph_observations WHERE active AND expires_at<=clock_timestamp() LIMIT 20",UUID.class);}
 public void expire(UUID user){int count=db.update("UPDATE rag.graph_observations SET active=false WHERE student_id=? AND active AND expires_at<=clock_timestamp()",user);if(count>0)db.queryForObject("SELECT rag.graph_mark('STUDENT',?)",Object.class,user);}
 public List<Map<String,Object>> allowedDocuments(UUID user){return rows("SELECT d.id,s.scope_key,s.desired_version,s.source_token,s.posted_version,s.dirty FROM rag.documents d JOIN rag.graph_scopes s ON s.scope_key='DOCUMENT:'||d.id::text WHERE d.status='READY' AND d.profile='bge-m3-79076464-1024-byte500-80-v1' AND rag.accessible(d.id,?) ORDER BY d.id LIMIT 200",user);}
 public List<Map<String,Object>> material(UUID user,UUID chunk,long revision){return rows("SELECT c.id,c.document_id,c.revision,c.ordinal,c.page,c.heading,c.body,c.checksum,d.filename,0.0 AS score FROM rag.chunks c JOIN rag.documents d ON d.id=c.document_id WHERE c.id=? AND c.revision=? AND d.revision=c.revision AND d.status='READY' AND c.profile=d.profile AND d.profile='bge-m3-79076464-1024-byte500-80-v1' AND rag.accessible(d.id,?)",chunk,revision,user);}
 public void bind(UUID job,int attempt,long fence,String mode,String reason,List<Map<String,Object>> path,List<Map<String,Object>> obs){
  db.update("INSERT INTO rag.job_graph_contexts(job_id,attempt,fence,mode,reason,context) VALUES (?,?,?,?,?,?::jsonb) ON CONFLICT(job_id,attempt,fence) DO UPDATE SET mode=EXCLUDED.mode,reason=EXCLUDED.reason,context=EXCLUDED.context,presented='[]'",job,attempt,fence,mode,reason,json.writeValueAsString(path));
  db.update("DELETE FROM rag.job_graph_observations WHERE job_id=? AND attempt=? AND fence=?",job,attempt,fence);
  for(var o:obs)db.update("INSERT INTO rag.job_graph_observations(job_id,attempt,fence,observation_id,source_revision) VALUES (?,?,?,?,?)",job,attempt,fence,o.get("id"),o.get("source_revision"));
 }
 public List<Map<String,Object>> context(UUID job,int attempt,long fence,boolean presented){var rows=rows("SELECT "+(presented?"presented":"context")+"::text AS data FROM rag.job_graph_contexts WHERE job_id=? AND attempt=? AND fence=?",job,attempt,fence);return rows.isEmpty()?List.of():json.readValue(rows.getFirst().get("data").toString(),List.class);}
 public void presented(UUID job,int attempt,long fence,List<?> graph){db.update("UPDATE rag.job_graph_contexts SET presented=?::jsonb WHERE job_id=? AND attempt=? AND fence=?",json.writeValueAsString(graph),job,attempt,fence);}
}
