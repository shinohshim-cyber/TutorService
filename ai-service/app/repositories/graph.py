"""Fixed Neo4j queries and atomic version/token/hash projection persistence."""
import hashlib
import json
import logging
from uuid import uuid4
from fastapi import HTTPException
from neo4j import AsyncGraphDatabase, Query
from app.schemas.graph import CATALOG

LABELS={'concept':'TutorConcept','chunk':'TutorDocumentChunk','student':'TutorStudent','observation':'TutorObservation','scope':'TutorGraphScope','schema':'TutorGraphSchema'}


class GraphRepository:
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
    async def constraints(self):
        rows=await self.run("SHOW CONSTRAINTS YIELD name,type,labelsOrTypes,properties WHERE name STARTS WITH 'tutor_' RETURN name,type,labelsOrTypes,properties")
        expected={f'tutor_{name}_v1':(label,'key' if name=='scope' else 'version' if name=='schema' else 'id') for name,label in LABELS.items()}
        found={r['name'] for r in rows if r['name'] in expected and r['type']=='UNIQUENESS' and r['labelsOrTypes']==[expected[r['name']][0]] and r['properties']==[expected[r['name']][1]]}
        return found==set(expected)

    async def schema_state(self):
        return await self.run('MATCH (s:TutorGraphSchema {version:1}) RETURN s.checksum AS checksum,s.storeId AS storeId')

    async def schema_checksum(self):
        return await self.run('MATCH (s:TutorGraphSchema {version:1}) RETURN s.checksum AS checksum')

    async def apply_schema(self, statements):
        for statement in statements:
            if statement.strip():await self.run(statement)

    async def record_schema(self, checksum):
        await self.run('MERGE (s:TutorGraphSchema {version:1}) ON CREATE SET s.checksum=$checksum,s.storeId=$id RETURN s.version',{'checksum':checksum,'id':str(uuid4())})

    async def project(self,payload):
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

    async def audit(self, keys):
        return await self.run('MATCH (s:TutorGraphScope) WHERE s.key IN $keys RETURN s.key AS key,s.version AS version,s.token AS token',{'keys':keys})

    async def lookup(self, payload):
        params={'student':str(payload.studentId),'studentKey':'STUDENT:'+str(payload.studentId),'seeds':payload.seeds,'documents':[str(d) for d in payload.documentIds],'observations':[str(o) for o in payload.observationIds],'now':payload.now,'catalog':CATALOG}
        scopes=await self.run('MATCH (s:TutorGraphScope) WHERE s.key IN [$studentKey,$catalogKey] RETURN s.key AS key,s.version AS version,s.token AS token',{**params,'catalogKey':'CATALOG:'+CATALOG})
        observations=await self.run('MATCH (s:TutorStudent {id:$student,scopeKey:$studentKey})-[:HAS_OBSERVATION]->(o:TutorObservation)-[:ABOUT]->(c:TutorConcept) WHERE o.studentId=$student AND o.scopeKey=$studentKey AND o.id IN $observations AND o.expiresAt>$now AND c.catalog=$catalog RETURN o.id AS id,c.id AS conceptId LIMIT 50',params)
        paths=await self.run('MATCH p=(c:TutorConcept)-[:PREREQUISITE_OF*0..2]->(seed:TutorConcept) WHERE seed.id IN $seeds AND all(n IN nodes(p) WHERE n:TutorConcept AND n.catalog=$catalog) RETURN c.id AS id,min(length(p)) AS depth ORDER BY depth,id LIMIT 12',params)
        items=await self.run('MATCH p=(c:TutorConcept)-[:PREREQUISITE_OF*0..2]->(seed:TutorConcept) WHERE seed.id IN $seeds AND all(n IN nodes(p) WHERE n:TutorConcept AND n.catalog=$catalog) WITH c,min(length(p)) AS depth MATCH (t:TutorDocumentChunk)-[:EXPLAINS]->(c) MATCH (s:TutorGraphScope {key:t.scopeKey}) WHERE t.documentId IN $documents AND s.key="DOCUMENT:"+t.documentId AND s.active AND t.catalog=$catalog RETURN DISTINCT t.id AS id,t.documentId AS documentId,t.revision AS revision,c.id AS conceptId,depth,s.key AS scopeKey,s.version AS version,s.token AS token ORDER BY depth,id LIMIT 50',params)
        return {'scopes':scopes,'paths':paths,'items':items,'observations':observations}
