package com.tutorservice.graph.service;
import java.util.*;
public final class GraphPolicy {
 private GraphPolicy(){}
 public static final String CATALOG="foundation-math-v1";
 public static List<String> seeds(String text,List<Map<String,Object>> concepts){
  record Match(String id,int length){}var matches=new ArrayList<Match>();
  for(var c:concepts)for(String alias:(List<String>)c.get("aliases"))if(text.contains(alias))matches.add(new Match(c.get("id").toString(),alias.length()));
  return matches.stream().sorted(Comparator.comparingInt(Match::length).reversed().thenComparing(Match::id)).map(Match::id).distinct().limit(3).toList();
 }
 public static void validate(List<Map<String,Object>> concepts,List<Map<String,Object>> edges){
  var ids=new HashSet<String>();for(var c:concepts)if(!ids.add(c.get("id").toString()))throw new IllegalArgumentException("Duplicate concept");
  var adjacency=new HashMap<String,List<String>>();ids.forEach(id->adjacency.put(id,new ArrayList<>()));var seen=new HashSet<String>();
  for(var e:edges){String from=e.get("before").toString(),to=e.get("after").toString();if(!ids.contains(from)||!ids.contains(to)||from.equals(to)||!seen.add(from+":"+to))throw new IllegalArgumentException("Invalid edge");adjacency.get(from).add(to);}
  var active=new HashSet<String>();var done=new HashSet<String>();for(String id:ids)visit(id,adjacency,active,done);
 }
 private static void visit(String id,Map<String,List<String>> adjacency,Set<String> active,Set<String> done){if(active.contains(id))throw new IllegalArgumentException("Cycle");if(done.contains(id))return;active.add(id);for(String next:adjacency.get(id))visit(next,adjacency,active,done);active.remove(id);done.add(id);}
}
