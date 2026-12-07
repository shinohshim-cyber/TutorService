"""Real PostgreSQL/Neo4j graph checks; only owned synthetic identities are mutated.
Default embedding/chat is a deterministic protocol fixture, never a quality claim.
--live checks the installed bge-m3/gemma4 pair with the shared model lease.
"""
import argparse,importlib.util,json,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/file);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
v=module('graph_rag_checks','scripts/verify-rag.py');g=module('graph_schema_checks','scripts/migrate-graph.py')
q,m,j,env,auth=v.q,v.m,v.j,v.env,v.auth


def projected(kind,id):
    key=kind+':'+id
    j.wait(lambda:env.sql("SELECT NOT dirty AND desired_version=posted_version FROM rag.graph_scopes WHERE scope_key='"+key+"'")=='t',90)


def search(c,query,strategy='HYBRID'):
    return c.call('POST','/learning/search',{'query':query,'strategy':strategy})[1]


def neo(query,params=None):
    # Operator-only fixture adapter. Application endpoints never accept a query.
    code="""import asyncio,os,json
from neo4j import AsyncGraphDatabase
async def main():
 async with AsyncGraphDatabase.driver('bolt://neo4j:7687',auth=('neo4j',os.environ['NEO4J_PASSWORD'])) as d:
  async with d.session(database='neo4j') as s:
   r=await s.run(QUERY,PARAMS);print(json.dumps(await r.data()))
asyncio.run(main())""".replace('QUERY',repr(query)).replace('PARAMS',repr(params or {}))
    return json.loads(env.command('exec','-T','ai-service','python','-c',code))


def cleanup():
    for s in j.SESSIONS:
        keys=m.keys(s)
        if keys:env.redis('checkpoint-redis','DEL',*keys)
    if j.SESSIONS:
        ids="'"+"','".join(j.SESSIONS)+"'"
        env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_job=NULL,active_turn=NULL WHERE id IN ('+ids+'); DELETE FROM aichat.ai_dead_letters WHERE job_id IN (SELECT id FROM aichat.ai_jobs WHERE session_id IN ('+ids+')); DELETE FROM aichat.ai_outbox_events WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_messages WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_jobs WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_turns WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_tombstones WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_cleanup WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_sessions WHERE id IN ('+ids+'); COMMIT')
    if v.DOCS:env.sql("DELETE FROM rag.documents WHERE id IN ('"+"','".join(v.DOCS)+"')")
    for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
    if auth.USER_IDS:
        ids="'"+"','".join(auth.USER_IDS)+"'";env.sql('DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
    if auth.INVITE_IDS:env.sql("DELETE FROM identity.teacher_signup_invitations WHERE id IN ('"+"','".join(auth.INVITE_IDS)+"')")
    for kind,ids in [('DOCUMENT',v.DOCS),('STUDENT',auth.USER_IDS)]:
        for id in ids:
            if env.sql("SELECT EXISTS(SELECT 1 FROM rag.graph_scopes WHERE scope_key='"+kind+':'+id+"')")=='t':projected(kind,id)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true');live=parser.parse_args().live
    original=list(env.COMPOSE);changed=False;stopped=False
    override=env.OUTPUT_ROOT/'graph-verification/compose.stub.yml';extra=str(uuid.uuid4());extra_key='DOCUMENT:'+extra
    c,other,teacher=auth.Client(),auth.Client(),auth.Client()
    try:
        env.command('stop','ai-worker','memory-worker')
        first=g.rpc('schema',{'version':1});assert first['ready'];assert g.rpc('schema',{'version':1})==first
        projected('CATALOG','foundation-math-v1')
        assert neo('CALL dbms.components() YIELD versions RETURN versions')[0]['versions'][0].startswith('5.26.')
        email=auth.email('graph');user=auth.signup(c,email)['id'];c.login(email)
        oe=auth.email('graph-other');outsider=auth.signup(other,oe)['id'];other.login(oe)
        te=auth.email('graph-teacher');auth.signup(teacher,te,requestedRole='TEACHER',teacherInvitationToken=auth.invitation(te));teacher.login(te)
        teacher.call('GET','/learning/graph/catalog',expected=403)
        assert len(c.call('GET','/learning/graph/catalog')[1]['concepts'])==12
        c.call('POST','/learning/search',{'query':'분수','strategy':'CYPHER'},400)
        c.call('POST','/learning/search',{'query':'분수','studentId':outsider},400)
        projected('STUDENT',user);projected('STUDENT',outsider)
        assert env.sql("SELECT has_table_privilege('tutor_ai','rag.graph_observations','SELECT')")=='f'
        g.rpc('project',dict(kind='DOCUMENT',entityId=extra,version=1,token=str(uuid.uuid4()),active=True,cypher='DELETE'),422)
        snap=dict(kind='DOCUMENT',entityId=extra,version=2,token=str(uuid.uuid4()),active=True,chunks=[dict(id=str(uuid.uuid4()),revision=1,concepts=['fraction'])])
        assert g.rpc('project',snap)['accepted'];assert g.rpc('project',snap)['accepted']
        assert not g.rpc('project',{**snap,'version':1,'token':str(uuid.uuid4())})['accepted']
        assert not g.rpc('project',{**snap,'token':str(uuid.uuid4())})['accepted']
        tomb={**snap,'version':3,'token':str(uuid.uuid4()),'active':False,'chunks':[]}
        assert g.rpc('project',tomb)['accepted'];assert not g.rpc('project',snap)['accepted']
        assert neo('MATCH (c:TutorDocumentChunk {scopeKey:$key}) RETURN count(c) AS n',{'key':extra_key})[0]['n']==0
        print('PASS GRAPH-01/02: Neo4j 5.26/driver, explicit checksum schema replay, catalog, strict payload, idempotency, reverse-order/token conflict and deletion tombstone',flush=True)
        if not live:
            override.parent.mkdir(parents=True,exist_ok=True);override.write_text('services:\n  ai-service:\n    environment:\n      RAG_OLLAMA_URL: http://ai-service:11436\n  ai-worker:\n    environment:\n      OLLAMA_URL: http://ai-service:11436\n',encoding='utf-8')
            env.COMPOSE+=['-f',str(override)];changed=True
            env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service')
            env.command('exec','-T','-d','ai-service','python','-c',(ROOT/'scripts/fixtures/ollama_rag_stub.py').read_text('utf-8'));j.wait(lambda:v.control('status'))
        docs=[]
        for n in range(6):
            d,_=v.upload(c,'분수 기초 반복 연습 '+str(n)+'\n분수의 크기와 표현을 연습합니다.',name='기초'+str(n)+'.txt');docs.append(d);v.ready(d['id'])
        prerequisite,_=v.upload(c,'통분\n공통 분모를 찾아 분모 맞추기를 먼저 연습합니다.',name='선수개념.txt');v.ready(prerequisite['id'])
        for d in docs+[prerequisite]:projected('DOCUMENT',d['id'])
        vector=search(c,'분수 덧셈','VECTOR');hybrid=search(c,'분수 덧셈')
        assert hybrid['mode']=='HYBRID_GRAPH_VECTOR',hybrid['graphReason']
        assert 'common-denominator' in {p['id'] for p in hybrid['learningPath']}
        assert all(0<=p['depth']<=2 for p in hybrid['learningPath']) and len(hybrid['items'])<=5
        if not live:
            assert prerequisite['id'] not in {x['documentId'] for x in vector['items']}
            assert prerequisite['id'] in {x['documentId'] for x in hybrid['items']} and hybrid['graphAddedChunks']>0
        assert search(other,'분수 덧셈')['items']==[]
        c.call('POST','/learning/documents/'+prerequisite['id']+'/grants',{'studentId':outsider})
        assert prerequisite['id'] in {x['documentId'] for x in search(other,'분수 덧셈')['items']}
        c.call('DELETE','/learning/documents/'+prerequisite['id']+'/grants/'+outsider)
        assert search(other,'분수 덧셈')['items']==[]
        print('PASS GRAPH-04: fixed 2-hop/5-result hybrid, PG ACL/grant revocation and prerequisite coverage '+json.dumps({'mode':'actual bge-m3' if live else 'protocol fixture','vectorPrerequisiteHit':prerequisite['id'] in {x['documentId'] for x in vector['items']},'hybridPrerequisiteHit':prerequisite['id'] in {x['documentId'] for x in hybrid['items']},'added':hybrid['graphAddedChunks']}),flush=True)

        s=j.session(c);q.extract(c,s,'통분이 어려워요.',kind='WEAKNESS');projected('STUDENT',user)
        obs=c.call('GET','/learning/graph/observations')[1]['items'];assert len(obs)==1 and obs[0]['conceptId']=='common-denominator'
        assert other.call('GET','/learning/graph/observations')[1]['items']==[]
        crossed=g.rpc('lookup',dict(studentId=outsider,seeds=['common-denominator'],documentIds=[],observationIds=[obs[0]['id']],now=time.time()))
        assert crossed['observations']==[] and crossed['items']==[]
        inferred=search(c,'먼저 무엇을 공부할까요?');assert any(p['selfReportedDifficulty'] for p in inferred['learningPath'])
        assert neo('MATCH (o:TutorObservation {id:$id}) RETURN keys(o) AS keys',{'id':obs[0]['id']})[0]['keys'] and not neo('MATCH (o:TutorObservation {id:$id}) WHERE o.value IS NOT NULL OR o.body IS NOT NULL RETURN o.id',{'id':obs[0]['id']})
        # Actual worker receives the bounded graph prompt; references are fenced.
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        active=j.session(c);started=time.monotonic();job=j.enqueue(c,active,'통분을 짧게 설명해 주세요.')['jobId'];j.wait(lambda:j.state(job,'SUCCEEDED'),150)
        assert env.sql("SELECT jsonb_array_length(context)>0 FROM rag.job_graph_contexts WHERE job_id='"+job+"'")=='t'
        assert env.sql("SELECT jsonb_array_length(presented)>0 FROM rag.job_graph_contexts WHERE job_id='"+job+"'")=='t'
        answer=next(row['body'] for row in c.call('GET','/ai/sessions/'+active+'/messages')[1]['items'] if row['role']=='ASSISTANT')
        assert '통분' in answer or '분모' in answer
        print('PASS GRAPH worker '+json.dumps({'model':'actual gemma4:e2b' if live else 'protocol fixture','graphPresented':True,'topicAnswer':True,'seconds':round(time.monotonic()-started,2)}),flush=True)
        env.command('stop','ai-worker')
        pending=j.session(c);pj,pe=m.claim(c,pending,'통분을 설명해 주세요.');loaded=m.memory(pj,pe)
        assert env.sql("SELECT count(*) FROM rag.job_graph_observations WHERE job_id='"+pj+"'")=='1'
        c.call('DELETE','/ai/memories/'+obs[0]['memoryId'],{'revision':obs[0]['sourceRevision']})
        m.memory(pj,pe,'늦은 답변',409);m.direct_stale(pj,pe)
        assert c.call('GET','/learning/graph/observations')[1]['items']==[]
        projected('STUDENT',user)
        assert neo('MATCH (o:TutorObservation {studentId:$id}) RETURN count(o) AS n',{'id':user})[0]['n']==0
        source_session=j.session(c);q.extract(c,source_session,'분수 덧셈이 어려워요.',kind='WEAKNESS');projected('STUDENT',user)
        source_obs=c.call('GET','/learning/graph/observations')[1]['items'];assert source_obs
        c.call('DELETE','/ai/sessions/'+source_session,expected=202)
        assert c.call('GET','/learning/graph/observations')[1]['items']==[]
        j.wait(lambda:env.sql("SELECT status NOT IN ('ACTIVE','CONFLICT') FROM memory.memories WHERE id='"+source_obs[0]['memoryId']+"'")=='t')
        projected('STUDENT',user)
        expiry_session=j.session(c);q.extract(c,expiry_session,'약분이 어려워요.',kind='WEAKNESS');projected('STUDENT',user)
        expiring=c.call('GET','/learning/graph/observations')[1]['items'];assert len(expiring)==1
        env.sql("UPDATE memory.memories SET expires_at=clock_timestamp()-interval '1 second' WHERE id='"+expiring[0]['memoryId']+"'")
        assert c.call('GET','/learning/graph/observations')[1]['items']==[]
        projected('STUDENT',user)
        assert neo('MATCH (o:TutorObservation {studentId:$id}) RETURN count(o) AS n',{'id':user})[0]['n']==0
        print('PASS GRAPH-03: source-linked own weakness/confidence/TTL, no raw graph text, actual worker graph context and deleted-observation stale checkpoint denial',flush=True)

        # Poison scope metadata cannot make graph material authoritative.
        env.sql("BEGIN; SELECT rag.graph_mark('STUDENT','"+user+"'); UPDATE rag.graph_scopes SET available_at=clock_timestamp()+interval '5 minutes' WHERE scope_key='STUDENT:"+user+"'; COMMIT")
        try:
            lag=search(c,'분수 덧셈');assert lag['mode']=='VECTOR_ONLY' and lag['graphReason']=='PROJECTION_PENDING'
        finally:env.sql("UPDATE rag.graph_scopes SET available_at=clock_timestamp() WHERE scope_key='STUDENT:"+user+"'")
        projected('STUDENT',user)
        neo('MATCH (s:TutorGraphScope {key:$key}) SET s.token=$token',{'key':'STUDENT:'+user,'token':str(uuid.uuid4())})
        mismatch=search(c,'분수 덧셈');assert mismatch['mode']=='VECTOR_ONLY' and mismatch['graphReason']=='PROJECTION_MISMATCH'
        env.sql("SELECT rag.graph_mark('STUDENT','"+user+"')");projected('STUDENT',user)
        # Even valid catalog IDs are rejected if the projected relationship is false.
        neo('MATCH (a:TutorConcept {id:"probability"}),(b:TutorConcept {id:"fraction-addition"}) CREATE (a)-[:PREREQUISITE_OF {fixture:$id}]->(b)',{'id':extra})
        try:
            poisoned=search(c,'분수 덧셈');assert poisoned['mode']=='VECTOR_ONLY' and poisoned['graphReason']=='INVALID_GRAPH_SOURCE'
        finally:neo('MATCH ()-[r:PREREQUISITE_OF {fixture:$id}]->() DELETE r',{'id':extra})
        env.command('stop','neo4j');stopped=True
        fallback=search(c,'분수 덧셈');assert fallback['mode']=='VECTOR_ONLY' and fallback['graphReason']=='GRAPH_UNAVAILABLE' and fallback['items']
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','neo4j');stopped=False
        j.wait(lambda:search(c,'분수 덧셈')['mode']=='HYBRID_GRAPH_VECTOR',60)
        c.call('DELETE','/learning/documents/'+prerequisite['id'],{'revision':1});assert prerequisite['id'] not in {x['documentId'] for x in search(c,'분수 덧셈')['items']}
        projected('DOCUMENT',prerequisite['id'])
        assert neo('MATCH (c:TutorDocumentChunk {documentId:$id}) RETURN count(c) AS n',{'id':prerequisite['id']})[0]['n']==0
        c.call('POST','/learning/documents/'+docs[0]['id']+'/grants',{'studentId':outsider})
        c.call('DELETE','/users/me',{'password':auth.PASSWORD},202)
        assert search(other,'분수 덧셈')['items']==[]
        projected('STUDENT',user)
        for d in docs:projected('DOCUMENT',d['id'])
        assert neo('MATCH (c:TutorDocumentChunk) WHERE c.documentId IN $ids RETURN count(c) AS n',{'ids':[d['id'] for d in docs]})[0]['n']==0
        print('PASS GRAPH-05/06: poisoned scope rejection, real Neo4j outage VECTOR_ONLY fallback, recovery and immediate PG delete denial with graph cleanup',flush=True)
    finally:
        if stopped:env.command('up','-d','--no-deps','--wait','--wait-timeout','120','neo4j')
        env.command('stop','ai-worker','memory-worker')
        try:cleanup()
        finally:
            env.COMPOSE[:]=original
            if changed:env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service');override.unlink(missing_ok=True)
            env.command('up','-d','--no-deps','--wait','--wait-timeout','120','backend','ai-worker','memory-worker')
        neo('MATCH (s:TutorGraphScope {key:$key}) DETACH DELETE s',{'key':extra_key})


if __name__=='__main__':main()
