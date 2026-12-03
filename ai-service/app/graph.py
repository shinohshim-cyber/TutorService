"""Fixed, bounded Neo4j projection/query adapter. PostgreSQL remains authoritative."""
import asyncio
import hashlib
import json
import logging
from pathlib import Path
from typing import Literal
from uuid import UUID,uuid4
from fastapi import HTTPException
from neo4j import AsyncGraphDatabase,Query
from pydantic import BaseModel,ConfigDict,Field,model_validator

CATALOG='foundation-math-v1'
IDS={'fraction','numerator','denominator','common-denominator','fraction-addition','simplification','multiplication','division','equation','function','probability','graph'}
MIGRATION=Path(__file__).with_name('graph_migrations')/'V001__learning_graph.cypher'
LABELS={'concept':'TutorConcept','chunk':'TutorDocumentChunk','student':'TutorStudent','observation':'TutorObservation','scope':'TutorGraphScope','schema':'TutorGraphSchema'}


class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class Concept(Strict):
    id:str
    label:str=Field(min_length=1,max_length=60)
    aliases:list[str]=Field(max_length=12)
class Edge(Strict):
    before:str
    after:str
class Chunk(Strict):
    id:UUID
    revision:int=Field(ge=1)
    concepts:list[str]=Field(max_length=3)
class Observation(Strict):
    id:UUID
    memoryId:UUID
    conceptId:str
    sourceRevision:int=Field(ge=1)
    confidence:float=Field(ge=0,le=1,allow_inf_nan=False)
    expiresAt:float=Field(gt=0,allow_inf_nan=False)
class Snapshot(Strict):
    kind:Literal['CATALOG','DOCUMENT','STUDENT']
    entityId:UUID|None=None
    version:int=Field(ge=1)
    token:UUID
    active:bool
    concepts:list[Concept]=Field(default_factory=list,max_length=32)
    edges:list[Edge]=Field(default_factory=list,max_length=64)
    chunks:list[Chunk]=Field(default_factory=list,max_length=100)
    observations:list[Observation]=Field(default_factory=list,max_length=50)
    @model_validator(mode='after')
    def validate_scope(self):
        if self.kind=='CATALOG':
            if self.entityId is not None or not self.active or self.chunks or self.observations or {c.id for c in self.concepts}!=IDS or len(self.concepts)!=len(IDS):raise ValueError('Catalog')
            validate_dag(self.edges)
        elif self.entityId is None or self.concepts or self.edges:raise ValueError('Scope')
        if self.kind=='DOCUMENT' and self.observations or self.kind=='STUDENT' and self.chunks:raise ValueError('Shape')
        if any(i not in IDS for c in self.chunks for i in c.concepts) or any(o.conceptId not in IDS for o in self.observations):raise ValueError('Concept')
        if not self.active and (self.chunks or self.observations):raise ValueError('Tombstone')
        if len({str(c.id) for c in self.chunks})!=len(self.chunks) or len({str(o.id) for o in self.observations})!=len(self.observations):raise ValueError('Duplicate')
        return self
    @property
    def key(self):return self.kind+':'+(str(self.entityId) if self.entityId else CATALOG)
class Lookup(Strict):
    studentId:UUID
    seeds:list[str]=Field(max_length=3)
    documentIds:list[UUID]=Field(max_length=200)
    observationIds:list[UUID]=Field(max_length=50)
    now:float=Field(gt=0,allow_inf_nan=False)
    @model_validator(mode='after')
    def allowed(self):
        if any(s not in IDS for s in self.seeds):raise ValueError('Seed')
        return self
class Audit(Strict):keys:list[str]=Field(max_length=20)
class Schema(Strict):version:Literal[1]=1


def validate_dag(edges):
    adjacency={id:[] for id in IDS};seen=set()
    for e in edges:
        if e.before not in IDS or e.after not in IDS or e.before==e.after or (e.before,e.after) in seen:raise ValueError('Edge')
        seen.add((e.before,e.after));adjacency[e.before].append(e.after)
    active,done=set(),set()
    def visit(id):
        if id in active:raise ValueError('Cycle')
        if id in done:return
        active.add(id)
        for nxt in adjacency[id]:visit(nxt)
        active.remove(id);done.add(id)
    for id in IDS:visit(id)


class Graph:
    def __init__(self,settings):
        logging.getLogger('neo4j').setLevel(logging.ERROR)
        self.driver=AsyncGraphDatabase.driver(settings.neo4j_uri,auth=('neo4j',settings.neo4j_password),connection_timeout=2,connection_acquisition_timeout=2,max_transaction_retry_time=0,max_connection_pool_size=4) if settings.neo4j_password else None
    async def close(self):
        if self.driver:await self.driver.close()
    async def run(self,query,params=None):
        if not self.driver:raise HTTPException(503,detail='Graph unavailable')
        async with self.driver.session(database='neo4j') as session:
            result=await session.run(Query(query,timeout=3),params or {})
            return await result.data()
    @staticmethod
    def checksum():return hashlib.sha256(MIGRATION.read_text(encoding='utf-8').replace('\r\n','\n').encode()).hexdigest()
    async def constraints(self):
        rows=await self.run("SHOW CONSTRAINTS YIELD name,type,labelsOrTypes,properties WHERE name STARTS WITH 'tutor_' RETURN name,type,labelsOrTypes,properties")
        expected={f'tutor_{name}_v1':(label,'key' if name=='scope' else 'version' if name=='schema' else 'id') for name,label in LABELS.items()}
        found={r['name'] for r in rows if r['name'] in expected and r['type']=='UNIQUENESS' and r['labelsOrTypes']==[expected[r['name']][0]] and r['properties']==[expected[r['name']][1]]}
        return found==set(expected)
    async def status(self):
        rows=await self.run('MATCH (s:TutorGraphSchema {version:1}) RETURN s.checksum AS checksum,s.storeId AS storeId')
        if not rows or rows[0]['checksum']!=self.checksum() or not await self.constraints():return {'ready':False,'reason':'SCHEMA_NOT_READY'}
        return {'ready':True,'version':1,'checksum':self.checksum(),'storeId':rows[0]['storeId']}
    async def schema(self,payload):
        existing=await self.run('MATCH (s:TutorGraphSchema {version:1}) RETURN s.checksum AS checksum')
        if existing and existing[0]['checksum']!=self.checksum():raise HTTPException(409,detail='Schema checksum mismatch')
        for statement in MIGRATION.read_text(encoding='utf-8').split(';'):
            if statement.strip():await self.run(statement)
        if not await self.constraints():raise HTTPException(409,detail='Constraint mismatch')
        await self.run('MERGE (s:TutorGraphSchema {version:1}) ON CREATE SET s.checksum=$checksum,s.storeId=$id RETURN s.version',{'checksum':self.checksum(),'id':str(uuid4())})
        return await self.status()
    async def project(self,payload):
        if not (await self.status())['ready']:raise HTTPException(503,detail='Graph not ready')
        data=payload.model_dump(mode='json');params={**data,'key':payload.key,'entity':str(payload.entityId) if payload.entityId else '', 'catalog':CATALOG,'hash':hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
        async with self.driver.session(database='neo4j') as session:
            async with await session.begin_transaction(timeout=5) as tx:
                row=await (await tx.run("MERGE (s:TutorGraphScope {key:$key}) ON CREATE SET s.version=0,s.kind=$kind SET s.lock=coalesce(s.lock,0)+1 RETURN s.version AS version,s.token AS token,s.payloadHash AS hash,s.kind AS kind",params)).single()
                if row['kind']!=payload.kind or row['version']>payload.version:return {'accepted':False,'reason':'STALE'}
                if row['version']==payload.version and (row['token']!=str(payload.token) or row['hash']!=params['hash']):return {'accepted':False,'reason':'CONFLICT'}
                if payload.kind=='CATALOG':
                    await tx.run('UNWIND $concepts AS item MERGE (c:TutorConcept {id:item.id}) SET c.label=item.label,c.catalog=$catalog',params)
                    await tx.run('MATCH (a:TutorConcept)-[r:PREREQUISITE_OF]->(b:TutorConcept) WHERE a.catalog=$catalog AND b.catalog=$catalog DELETE r',params)
                    await tx.run('UNWIND $edges AS e MATCH (a:TutorConcept {id:e.before}),(b:TutorConcept {id:e.after}) MERGE (a)-[:PREREQUISITE_OF]->(b)',params)
                elif payload.kind=='DOCUMENT':
                    collision=await (await tx.run('MATCH (c:TutorDocumentChunk) WHERE c.id IN [x IN $chunks|x.id] AND c.scopeKey<>$key RETURN count(c) AS count',params)).single()
                    if collision['count']:raise HTTPException(409,detail='Identity conflict')
                    await tx.run('MATCH (c:TutorDocumentChunk {scopeKey:$key}) DETACH DELETE c',params)
                    if payload.active:
                        await tx.run('UNWIND $chunks AS item CREATE (c:TutorDocumentChunk {id:item.id,documentId:$entity,revision:item.revision,scopeKey:$key,catalog:$catalog}) WITH c,item UNWIND item.concepts AS cid MATCH (concept:TutorConcept {id:cid}) MERGE (c)-[:EXPLAINS]->(concept)',params)
                else:
                    collision=await (await tx.run('MATCH (o:TutorObservation) WHERE o.id IN [x IN $observations|x.id] AND o.scopeKey<>$key RETURN count(o) AS count',params)).single()
                    if collision['count']:raise HTTPException(409,detail='Identity conflict')
                    await tx.run('MATCH (o:TutorObservation {scopeKey:$key}) DETACH DELETE o',params)
                    await tx.run('MATCH (s:TutorStudent {scopeKey:$key}) DETACH DELETE s',params)
                    if payload.active and payload.observations:
                        await tx.run("CREATE (s:TutorStudent {id:$entity,scopeKey:$key}) WITH s UNWIND $observations AS item CREATE (o:TutorObservation {id:item.id,studentId:$entity,scopeKey:$key,memoryId:item.memoryId,sourceRevision:item.sourceRevision,confidence:item.confidence,expiresAt:item.expiresAt,kind:'SELF_REPORTED_DIFFICULTY'}) WITH s,o,item MATCH (c:TutorConcept {id:item.conceptId}) MERGE (s)-[:HAS_OBSERVATION]->(o) MERGE (o)-[:ABOUT]->(c)",params)
                await tx.run('MATCH (s:TutorGraphScope {key:$key}) SET s.version=$version,s.token=$token,s.payloadHash=$hash,s.active=$active RETURN s.version',params)
                await tx.commit()
        return {'accepted':True,'version':payload.version,'token':str(payload.token)}
    async def audit(self,payload):
        return {'items':await self.run('MATCH (s:TutorGraphScope) WHERE s.key IN $keys RETURN s.key AS key,s.version AS version,s.token AS token',{'keys':payload.keys})}
    async def lookup(self,payload):
        status=await self.status()
        if not status['ready']:return {**status,'paths':[],'items':[],'observations':[]}
        params={'student':str(payload.studentId),'studentKey':'STUDENT:'+str(payload.studentId),'seeds':payload.seeds,'documents':[str(d) for d in payload.documentIds],'observations':[str(o) for o in payload.observationIds],'now':payload.now,'catalog':CATALOG}
        scopes=await self.run('MATCH (s:TutorGraphScope) WHERE s.key IN [$studentKey,$catalogKey] RETURN s.key AS key,s.version AS version,s.token AS token',{**params,'catalogKey':'CATALOG:'+CATALOG})
        observations=await self.run('MATCH (s:TutorStudent {id:$student,scopeKey:$studentKey})-[:HAS_OBSERVATION]->(o:TutorObservation)-[:ABOUT]->(c:TutorConcept) WHERE o.studentId=$student AND o.scopeKey=$studentKey AND o.id IN $observations AND o.expiresAt>$now AND c.catalog=$catalog RETURN o.id AS id,c.id AS conceptId LIMIT 50',params)
        paths=await self.run('MATCH p=(c:TutorConcept)-[:PREREQUISITE_OF*0..2]->(seed:TutorConcept) WHERE seed.id IN $seeds AND all(n IN nodes(p) WHERE n:TutorConcept AND n.catalog=$catalog) RETURN c.id AS id,min(length(p)) AS depth ORDER BY depth,id LIMIT 12',params)
        items=await self.run('MATCH p=(c:TutorConcept)-[:PREREQUISITE_OF*0..2]->(seed:TutorConcept) WHERE seed.id IN $seeds AND all(n IN nodes(p) WHERE n:TutorConcept AND n.catalog=$catalog) WITH c,min(length(p)) AS depth MATCH (t:TutorDocumentChunk)-[:EXPLAINS]->(c) MATCH (s:TutorGraphScope {key:t.scopeKey}) WHERE t.documentId IN $documents AND s.key="DOCUMENT:"+t.documentId AND s.active AND t.catalog=$catalog RETURN DISTINCT t.id AS id,t.documentId AS documentId,t.revision AS revision,c.id AS conceptId,depth,s.key AS scopeKey,s.version AS version,s.token AS token ORDER BY depth,id LIMIT 50',params)
        return {**status,'scopes':scopes,'paths':paths,'items':items,'observations':observations}
