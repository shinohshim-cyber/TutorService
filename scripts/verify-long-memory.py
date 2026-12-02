"""Real PostgreSQL/Redis/HTTP/extraction worker verification, owned synthetic UUIDs only."""
import base64
import concurrent.futures
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import threading
import time
import urllib.request
import urllib.error
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('short_checks',ROOT/'scripts/verify-memory.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
j,env,auth=m.j,m.env,m.auth


def rpc(path,data,expected=200,bearer=None):
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode();now=int(time.time())
    settings=dict(line.split('=',1) for line in (ROOT/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    claims={'iss':'tutor-memory-worker','aud':'tutor-spring','sub':'memory-worker','scope':'memory:worker','iat':now,'nbf':now,'exp':now+30,'jti':str(uuid.uuid4()),'bodyHash':hashlib.sha256(raw).hexdigest()}
    enc=lambda b:base64.urlsafe_b64encode(b).decode().rstrip('=')
    unsigned=enc(b'{"alg":"HS256"}')+'.'+enc(json.dumps(claims).encode())
    token=unsigned+'.'+enc(hmac.new(bytes.fromhex(settings['AI_MEMORY_WORKER_JWT_KEY']),unsigned.encode(),hashlib.sha256).digest())
    req=urllib.request.Request('http://127.0.0.1:18080/internal/v1/memory'+path,data=raw,headers={'Authorization':'Bearer '+(bearer or token),'Content-Type':'application/json'})
    try:r=urllib.request.urlopen(req,timeout=15)
    except urllib.error.HTTPError as e:r=e
    body=r.read();assert r.code==expected,f'Memory RPC {path}: expected {expected}, got {r.code}'
    return json.loads(body) if body else None


def items(c):return c.call('GET','/ai/memories')[1]['items']
def close(c,s):c.call('POST','/ai/sessions/'+s+'/close',{})
def turn(c,s,q):
    job,e=m.claim(c,s,q);m.complete(job,e,'가상 학습 답변입니다.');return job
def execution(x,w):return {**{k:x[k] for k in ('attempt','fence','epoch')},'workerId':w}
def extract(c,s,value,kind='GOAL'):
    turn(c,s,value);close(c,s);w=str(uuid.uuid4());x=rpc('/claim',{'workerId':w})
    assert env.sql("SELECT session_id FROM aichat.ai_extraction_reservations WHERE id='"+x['id']+"'")==s
    e=execution(x,w);candidates=[{'sourceId':x['sources'][0]['sourceId'],'type':kind,'value':value}]
    rpc('/jobs/'+x['id']+'/stage',{**e,'candidates':candidates},204)
    rpc('/jobs/'+x['id']+'/complete',e);rpc('/jobs/'+x['id']+'/complete',e)
    return x,e


def main():
    c,other,teacher=auth.Client(),auth.Client(),auth.Client();fault='long_fixture_'+uuid.uuid4().hex
    try:
        env.command('stop','ai-worker','memory-worker')
        email=auth.email('long');profile=auth.signup(c,email);c.login(email);user=profile['id']
        oe=auth.email('long-other');auth.signup(other,oe);other.login(oe)
        te=auth.email('long-teacher');auth.signup(teacher,te,requestedRole='TEACHER',teacherInvitationToken=auth.invitation(te));teacher.login(te)
        teacher.call('GET','/ai/memories',expected=403)
        rpc('/claim',{'workerId':str(uuid.uuid4())},401,bearer='invalid')
        assert env.sql("SELECT has_table_privilege('tutor_ai','memory.memories','SELECT')")=='f'
        assert items(c)==items(other)==[]

        # Actual memory worker, compression + close overlap, batch cursor >4 and private filtering.
        s=j.session(c)
        for n in range(6):turn(c,s,'목표는 분수 이해입니다.')
        close(c,s)
        private=j.session(c);turn(c,private,'목표는 분수입니다. 전화 010-1234-5678');close(c,private)
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','memory-worker')
        j.wait(lambda:env.sql("SELECT count(*) FROM aichat.ai_extraction_reservations r JOIN aichat.ai_sessions s ON s.id=r.session_id WHERE s.student_id='"+user+"' AND r.status<>'SUCCEEDED'")=='0')
        env.command('stop','memory-worker')
        goal=items(c)[0];assert len(items(c))==1 and len(goal['sources'])==6
        assert env.sql("SELECT round(extract(epoch FROM expires_at-last_evidence_at)/86400)::int FROM memory.memories WHERE id='"+goal['id']+"'")=='180'
        assert env.sql("SELECT count(*) FROM memory.staging WHERE student_id='"+user+"'")=='0'
        other.call('PATCH','/ai/memories/'+goal['id'],{'revision':goal['revision'],'value':'목표는 함수입니다.'},404)
        page=c.call('GET','/ai/memories?limit=1')[1];assert page['items'][0]['id']==goal['id']
        print('PASS LONG-01: actual LangGraph worker, compression/close overlap, >4 source paging, source merge, private source exclusion and student isolation',flush=True)

        # Same fingerprint new session retains source; deletion of one session keeps remaining evidence.
        second=j.session(c);extract(c,second,'목표는 분수 이해입니다.')
        assert len(items(c)[0]['sources'])==7
        c.call('DELETE','/ai/sessions/'+s,expected=202)
        assert len(items(c)[0]['sources'])==1
        active=j.session(c);job,e=m.claim(c,active,'분수 학습 목표를 알려 주세요.')
        loaded=m.memory(job,e);assert loaded['memories'][0]['id']==goal['id']
        candidate=m.memory(job,e,'삭제 전 생성된 후보')
        # Manual edit clears all heads and invalidates an in-flight generation and extraction.
        pending=j.session(c);turn(c,pending,'힌트 학습을 선호합니다.');close(c,pending)
        w=str(uuid.uuid4());x=rpc('/claim',{'workerId':w});xe=execution(x,w)
        rpc('/jobs/'+x['id']+'/stage',{**xe,'candidates':[{'sourceId':x['sources'][0]['sourceId'],'type':'PREFERENCE','value':'힌트 학습을 선호합니다.'}]},204)
        goal=items(c)[0]
        edited=c.call('PATCH','/ai/memories/'+goal['id'],{'revision':goal['revision'],'value':'목표는 함수 이해입니다.'})[1]
        assert edited['manual'] and edited['sources']==[]
        rpc('/jobs/'+x['id']+'/complete',xe,409)
        m.memory(job,e,'늦은 저장',409);m.direct_stale(job,e)
        j.rpc('/jobs/'+job+'/result',{**e,'body':'삭제 전 생성된 후보','resultHash':hashlib.sha256('삭제 전 생성된 후보'.encode()).hexdigest(),**candidate},409)
        assert env.sql("SELECT count(*) FROM aichat.ai_context_heads h JOIN aichat.ai_sessions s ON s.id=h.session_id WHERE s.student_id='"+user+"' AND h.config IS NOT NULL")=='0'
        c.call('PATCH','/ai/memories/'+goal['id'],{'revision':goal['revision'],'value':'목표는 약분입니다.'},409)
        # Finish re-fenced pending extraction then check manual slot priority.
        env.sql("UPDATE aichat.ai_extraction_reservations SET available_at=now() WHERE id='"+x['id']+"'")
        x2=rpc('/claim',{'workerId':w});assert x2['id']==x['id'] and x2['fence']>x['fence']
        e2=execution(x2,w);rpc('/jobs/'+x2['id']+'/complete',e2)
        third=j.session(c);extract(c,third,'목표는 분수 이해입니다.')
        assert items(c)[0]['value']=='목표는 함수 이해입니다.'
        print('PASS LONG-02: multiple sources, cross-session retrieval, edit revision/epoch, stale FastAPI/final rejection, extraction re-fencing and manual priority',flush=True)

        # Suppression persists after deletion and raw history survives.
        c.call('DELETE','/ai/memories/'+edited['id'],{'revision':edited['revision']})
        assert env.sql("SELECT value IS NULL FROM memory.memories WHERE id='"+edited['id']+"'")=='t'
        fourth=j.session(c);extract(c,fourth,'목표는 함수 이해입니다.')
        assert items(c)==[]
        assert c.call('GET','/ai/sessions/'+third+'/messages')[1]['items']
        print('PASS LONG-03: delete wipes value, preserves originals and blocks repeated old source/fingerprint extraction',flush=True)

        # Conflict exclusion, manual resolution, typed TTL and atomic rollback of publication.
        ws=j.session(other);extract(other,ws,'통분이 어려워요.','WEAKNESS')
        ws2=j.session(other);extract(other,ws2,'통분이 아직 어려워요.','WEAKNESS')
        conflicts=items(other);assert len(conflicts)==2 and all(x['status']=='CONFLICT' for x in conflicts)
        q=j.session(other);qj,qe=m.claim(other,q,'통분 질문');assert m.memory(qj,qe)['memories']==[]
        other.call('POST','/ai/jobs/'+qj+'/cancel')
        resolved=other.call('PATCH','/ai/memories/'+conflicts[0]['id'],{'revision':conflicts[0]['revision'],'value':'통분 연습이 필요해요.'})[1]
        assert len(items(other))==1 and resolved['manual']
        ps=j.session(other);turn(other,ps,'힌트로 학습하는 것을 선호합니다.');close(other,ps)
        w=str(uuid.uuid4());x=rpc('/claim',{'workerId':w});xe=execution(x,w)
        rpc('/jobs/'+x['id']+'/stage',{**xe,'candidates':[{'sourceId':x['sources'][0]['sourceId'],'type':'GOAL','value':'원문에 없는 목표'}]},400)
        rpc('/jobs/'+x['id']+'/stage',{**xe,'candidates':[{'sourceId':x['sources'][0]['sourceId'],'type':'PREFERENCE','value':'힌트로 학습하는 것을 선호합니다.'}]},204)
        env.sql("CREATE FUNCTION memory."+fault+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic publication rollback'; END $$; CREATE TRIGGER "+fault+" BEFORE INSERT ON memory.changes FOR EACH ROW EXECUTE FUNCTION memory."+fault+'()')
        rpc('/jobs/'+x['id']+'/complete',xe,503)
        assert len(items(other))==1
        env.sql('DROP TRIGGER '+fault+' ON memory.changes; DROP FUNCTION memory.'+fault+'()')
        rpc('/jobs/'+x['id']+'/complete',xe)
        page=other.call('GET','/ai/memories?limit=1')[1]
        assert page['hasMore'] and page['nextCursor']
        nextpage=other.call('GET','/ai/memories?limit=1&cursor='+page['nextCursor'])[1]
        assert nextpage['items'][0]['id']!=page['items'][0]['id']
        assert env.sql("SELECT string_agg(type||':'||round(extract(epoch FROM expires_at-last_evidence_at)/86400)::int,',' ORDER BY type) FROM memory.memories WHERE student_id='"+auth.USER_IDS[1]+"' AND status='ACTIVE'")=='PREFERENCE:365,WEAKNESS:90'
        print('PASS LONG-01/02: conflict is not retrieved, manual resolution, unsupported evidence rejected and publication rollback is atomic',flush=True)

        # Final close waits for a nonterminal job; expired referenced memory immediately blocks writes.
        cs=j.session(other);cj,ce=m.claim(other,cs,'분수 단원 복습을 완료했습니다.');close(other,cs)
        assert env.sql("SELECT count(*) FROM aichat.ai_extraction_reservations WHERE session_id='"+cs+"'")=='0'
        m.complete(cj,ce,'가상 완료 답변')
        assert env.sql("SELECT count(*) FROM aichat.ai_extraction_reservations WHERE session_id='"+cs+"'")=='1'
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','memory-worker')
        j.wait(lambda:any(v['type']=='PROGRESS' for v in items(other)))
        env.command('stop','memory-worker')
        exp=next(v for v in items(other) if v['type']=='PROGRESS')
        # Real simultaneous extraction completion/source deletion cannot leave visible memory.
        race=j.session(other);turn(other,race,'목표는 방정식 학습입니다.');close(other,race)
        w=str(uuid.uuid4());rx=rpc('/claim',{'workerId':w});re=execution(rx,w)
        rpc('/jobs/'+rx['id']+'/stage',{**re,'candidates':[{'sourceId':rx['sources'][0]['sourceId'],'type':'GOAL','value':'목표는 방정식 학습입니다.'}]},204)
        barrier=threading.Barrier(2)
        def finish_race():
            barrier.wait()
            try:rpc('/jobs/'+rx['id']+'/complete',re)
            except AssertionError as error:assert 'got 409' in str(error)
        def delete_race():barrier.wait();other.call('DELETE','/ai/sessions/'+race,expected=202)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(finish_race),pool.submit(delete_race)]
            for future in futures:future.result()
        assert not any(v['type']=='GOAL' for v in items(other))
        j.wait(lambda:env.sql("SELECT count(*) FROM memory.memories WHERE student_id='"+auth.USER_IDS[1]+"' AND type='GOAL' AND value IS NOT NULL")=='0')
        exs=j.session(other);exj,exe=m.claim(other,exs,'복습 완료 진도 질문');m.memory(exj,exe)
        env.sql("UPDATE memory.memories SET expires_at=now()-interval '1 second' WHERE id='"+exp['id']+"'")
        m.memory(exj,exe,'만료 후 답변',409);m.direct_stale(exj,exe)
        j.wait(lambda:env.sql("SELECT value IS NULL FROM memory.memories WHERE id='"+exp['id']+"'")=='t')
        other.call('DELETE','/users/me',{'password':auth.PASSWORD},202)
        j.wait(lambda:env.sql("SELECT count(*) FROM memory.memories WHERE student_id='"+auth.USER_IDS[1]+"' AND value IS NOT NULL")=='0')
        print('PASS LONG-03: closing running session delays extraction, expiry rejects in-flight writes before cleanup, account deletion wipes values',flush=True)
    finally:
        env.command('stop','ai-worker','memory-worker')
        env.sql('DROP TRIGGER IF EXISTS '+fault+' ON memory.changes; DROP FUNCTION IF EXISTS memory.'+fault+'()')
        for s in j.SESSIONS:
            own=m.keys(s)
            if own:env.redis('checkpoint-redis','DEL',*own)
        if j.SESSIONS:
            ids="'"+"','".join(j.SESSIONS)+"'"
            env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_job=NULL,active_turn=NULL WHERE id IN ('+ids+'); DELETE FROM aichat.ai_dead_letters WHERE job_id IN (SELECT id FROM aichat.ai_jobs WHERE session_id IN ('+ids+')); DELETE FROM aichat.ai_outbox_events WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_messages WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_jobs WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_turns WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_tombstones WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_cleanup WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_sessions WHERE id IN ('+ids+'); COMMIT')
        for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'";env.sql('DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
        if auth.INVITE_IDS:env.sql("DELETE FROM identity.teacher_signup_invitations WHERE id IN ('"+"','".join(auth.INVITE_IDS)+"')")
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker','memory-worker')


if __name__=='__main__':main()
