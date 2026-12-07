"""Real DB/Redis/STOMP job tests. Only generated UUID fixtures are removed.

The worker is stopped/recreated for deterministic claims and controlled failures;
finally restores the real worker and all temporarily changed Redis ACL settings.
--live uses the actual installed Ollama without a protocol fixture.
"""
import argparse
import concurrent.futures
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
import base64

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('chat_protocol',ROOT/'scripts/verify-chat.py')
chat=importlib.util.module_from_spec(spec);spec.loader.exec_module(chat)
auth,env=chat.auth,chat.env
SESSIONS=[]
TOKENS=[]

def wait(work, timeout=35):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:result=work()
        except (RuntimeError,urllib.error.URLError):result=None
        if result:return result
        threading.Event().wait(.15)
    raise AssertionError('Timed out waiting for controlled job state')

def rpc(path,data=None,expected=200,changes=None,bearer=None):
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode() if data is not None else b''
    settings=dict(line.split('=',1) for line in env.ENV_FILE.read_text(encoding='utf-8').splitlines() if '=' in line and not line.startswith('#'))
    now=int(time.time())
    claims={'iss':'tutor-worker','aud':['tutor-spring'],'sub':'ai-worker','scope':'ai:worker','jti':str(uuid.uuid4()),'iat':now,'nbf':now,'exp':now+30,'bodyHash':hashlib.sha256(raw).hexdigest()}
    claims.update(changes or {})
    enc=lambda v:base64.urlsafe_b64encode(v).decode().rstrip('=')
    signing=enc(b'{"alg":"HS256","typ":"JWT"}')+'.'+enc(json.dumps(claims,separators=(',',':')).encode())
    token=signing+'.'+enc(hmac.new(bytes.fromhex(settings['AI_WORKER_JWT_KEY']),signing.encode(),hashlib.sha256).digest())
    TOKENS.append(token)
    req=urllib.request.Request('http://127.0.0.1:18080/internal/v1/ai'+path,data=raw if data is not None else None,headers={'Authorization':'Bearer '+(bearer if bearer is not None else token),'Content-Type':'application/json'})
    try:response=urllib.request.urlopen(req,timeout=15)
    except urllib.error.HTTPError as error:response=error
    payload=response.read()
    code=json.loads(payload).get('code','response') if payload else 'empty'
    assert response.code in (expected if isinstance(expected,tuple) else (expected,)),f'Internal {path}: expected {expected}, got {response.code} ({code})'
    return json.loads(payload) if payload else None

def session(c):
    result=c.call('POST','/ai/sessions',{'title':'비동기 가상 상담'},201)[1];SESSIONS.append(result['id']);return result['id']

def enqueue(c,s,body='분수 가상 질문',key=None,expected=202):
    return c.call('POST','/ai/sessions/'+s+'/messages',{'clientMessageId':key or str(uuid.uuid4()),'body':body},expected)[1]

def job(c,id):return c.call('GET','/ai/jobs/'+id)[1]
def claimed(id,worker=None):return rpc('/jobs/'+id+'/claim',{'workerId':worker or str(uuid.uuid4())})
def execution(c,worker):return {'workerId':worker,'generation':c['generation'],'attempt':c['attempt'],'fence':c['fence']}
def result(id,e,body='분모를 맞추면 3/4입니다.',expected=200):return rpc('/jobs/'+id+'/result',{**e,'body':body,'resultHash':hashlib.sha256(body.encode()).hexdigest()},expected)
def state(id,status):return env.sql("SELECT status FROM aichat.ai_jobs WHERE id='"+id+"'")==status
def stream_entries():
    raw=env.command('exec','-T','redis','sh','-c','export REDISCLI_AUTH="$REDIS_PASSWORD"; redis-cli --json XRANGE tutor:ai:jobs - +')
    return json.loads(raw)
def entries(id):return [row for row in stream_entries() if id in row[1]]

def control(action):
    code="import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:11435/control/"+action+"',timeout=2).read().decode())"
    return json.loads(env.command('exec','-T','ai-service','python','-c',code))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true');live=parser.parse_args().live
    student,twin,other,teacher=auth.Client(),auth.Client(),auth.Client(),auth.Client()
    override=env.OUTPUT_ROOT/'ai-async-verification/compose.stub.yml'
    original=list(env.COMPOSE);changed=False;xadd_blocked=False;xack_blocked=False
    fault='job_fixture_'+uuid.uuid4().hex
    try:        env.command('stop','memory-worker')

        email=auth.email('jobs');profile=auth.signup(student,email);student.login(email);twin.login(email)
        other_email=auth.email('other');auth.signup(other,other_email);other.login(other_email)
        te=auth.email('teacher');auth.signup(teacher,te,requestedRole='TEACHER',teacherInvitationToken=auth.invitation(te));teacher.login(te)
        teacher.call('POST','/ai/sessions',{},403)
        s=session(student)
        student.call('POST','/ai/sessions',{'threadId':str(uuid.uuid4())},400)
        other.call('GET','/ai/sessions/'+s+'/messages',expected=404)
        student.call('POST','/ai/sessions/'+s+'/turns',{'clientMessageId':str(uuid.uuid4()),'body':'old sync'},410)
        if live:
            env.command('exec','-T','ai-worker','python','-c',"from pathlib import Path; Path('/tmp/tutor-context-metrics.json').unlink(missing_ok=True)")
            start=time.monotonic();registered=enqueue(student,s,'1/2 + 1/4의 풀이와 최종 기약분수 결과를 한국어 일반 텍스트로 설명해 주세요.')
            final=wait(lambda:job(student,registered['jobId']) if state(registered['jobId'],'SUCCEEDED') else None,120)
            messages=student.call('GET','/ai/sessions/'+s+'/messages')[1]['items'];answer=next(m['body'] for m in messages if m['role']=='ASSISTANT')
            assert re.search(r'3\s*/\s*4|4분의\s*3|\\frac\{3\}\{4\}',answer)
            assert env.sql("SELECT config IS NOT NULL FROM aichat.ai_context_heads WHERE session_id='"+s+"'")=='t'
            usage=wait(lambda:json.loads(env.command('exec','-T','ai-worker','python','-c',"from pathlib import Path; print(Path('/tmp/tutor-context-metrics.json').read_text())")))
            assert usage['promptTokens']<=usage['estimatedTokens']<=2560 and usage['outputTokens']<=256 and usage['thinking'] is False
            out=env.OUTPUT_ROOT/'context-verification/live-result.json';out.parent.mkdir(parents=True,exist_ok=True)
            metrics={'elapsedSeconds':round(time.monotonic()-start,3),'attempt':final['attempt'],'answerBytes':len(answer.encode()),'qualityArithmetic':True,'usage':usage}
            out.write_text(json.dumps(metrics),encoding='utf-8');print('PASS LIVE: actual async worker/Ollama answer persisted '+json.dumps(metrics),flush=True);return

        env.command('stop','ai-worker')
        # All manual execution APIs are exercised through the actual worker JWT filter.
        rpc('/metrics',expected=401,changes={'aud':['tutor-web']})
        rpc('/metrics',expected=401,changes={'scope':'admin'})
        rpc('/metrics',expected=401,changes={'bodyHash':'bad'})
        rpc('/metrics',expected=401,changes={'exp':1})
        rpc('/metrics',expected=401,bearer=student.access)
        rpc('/metrics')
        legacy=str(uuid.uuid4())
        env.sql("INSERT INTO aichat.ai_turns(id,session_id,client_message_id,request_hash,status,fence) VALUES ('"+legacy+"','"+s+"','"+str(uuid.uuid4())+"',repeat('0',64),'SUCCEEDED',0); INSERT INTO aichat.ai_messages(id,session_id,turn_id,message_seq,role,body) VALUES ('"+str(uuid.uuid4())+"','"+s+"','"+legacy+"',1,'USER','legacy question'),('"+str(uuid.uuid4())+"','"+s+"','"+legacy+"',2,'ASSISTANT','legacy answer'); UPDATE aichat.ai_sessions SET next_seq=3 WHERE id='"+s+"'")
        barrier=threading.Barrier(2);key=str(uuid.uuid4())
        def send(c):barrier.wait();return enqueue(c,s,key=key)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:one,two=[f.result() for f in [pool.submit(send,student),pool.submit(send,twin)]]
        assert one['jobId']==two['jobId'];j1=one['jobId']
        enqueue(student,s,'different',key,409)
        other.call('GET','/ai/jobs/'+j1,expected=404)
        teacher.call('GET','/ai/jobs/'+j1,expected=403)
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+j1+"'")=='1'
        fs=session(student)
        env.sql("CREATE FUNCTION aichat."+fault+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.session_id='"+fs+"'::uuid THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+fault+" BEFORE INSERT ON aichat.ai_outbox_events FOR EACH ROW EXECUTE FUNCTION aichat."+fault+"()")
        try:
            enqueue(student,fs,expected=503)
            assert env.sql("SELECT count(*) FROM aichat.ai_jobs WHERE session_id='"+fs+"'")=='0'
            assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='"+fs+"'")=='0'
        finally:env.sql('DROP TRIGGER IF EXISTS '+fault+' ON aichat.ai_outbox_events; DROP FUNCTION IF EXISTS aichat.'+fault+'()')
        print('PASS JOB-01/SECURITY: student scope, worker JWT, concurrent idempotency and atomic registration rollback',flush=True)

        worker=str(uuid.uuid4());c1=claimed(j1,worker);e1=execution(c1,worker)
        assert c1['input']['history']==[]  # Phase6 context comes only from the accepted unexpired head.
        legacy_messages=student.call('GET','/ai/sessions/'+s+'/messages')[1]['items']
        assert any(m['body']=='legacy answer' for m in legacy_messages)
        rpc('/jobs/'+j1+'/claim',{'workerId':str(uuid.uuid4())},409)
        j2=enqueue(student,s)['jobId'];rpc('/jobs/'+j2+'/claim',{'workerId':worker},409)
        worker3=str(uuid.uuid4());s2=session(student);j3=enqueue(student,s2)['jobId'];c3=claimed(j3,worker3);e3=execution(c3,worker3)
        rpc('/jobs/'+j1+'/heartbeat',e1,204);rpc('/jobs/'+j1+'/heartbeat',{**e1,'fence':e1['fence']+1},409)
        receiver=chat.Stomp(student.access);receiver.subscribe()
        rpc('/jobs/'+j1+'/preview',{**e1,'seq':1,'delta':'저장 전 가상 미리보기'},204)
        event=receiver.event(j1);assert event['type']=='AI_PREVIEW' and event['payload']['provisional']
        rpc('/jobs/'+j1+'/preview',{**e1,'seq':1,'delta':'duplicate'},204)
        rpc('/jobs/'+j1+'/preview',{**e1,'seq':3,'delta':'gap'},409)
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+j1+"' AND role='ASSISTANT'")=='0'
        final=result(j1,e1);assert final['status']=='SUCCEEDED'
        packet=receiver.event(j1);assert packet['type']=='AI_FINAL'
        assert result(j1,e1)['answerMessageId']==final['answerMessageId']
        result(j1,e1,'different hash',409)
        assert student.call('POST','/ai/jobs/'+j1+'/cancel')[1]['status']=='SUCCEEDED'
        assert student.call('POST','/ai/jobs/'+j2+'/cancel')[1]['status']=='CANCELLED'
        assert student.call('POST','/ai/jobs/'+j2+'/cancel')[1]['status']=='CANCELLED'
        student.call('POST','/ai/sessions/'+s2+'/close');result(j3,e3)
        enqueue(student,s2,expected=409)
        print('PASS JOB-02/04/STREAM-01: thread serialization/independence, preview/final and accepted-result idempotency',flush=True)

        cancel_s=session(student);cancel_j=enqueue(student,cancel_s)['jobId'];cc=claimed(cancel_j,worker);ce=execution(cc,worker)
        student.call('POST','/ai/jobs/'+cancel_j+'/cancel');result(cancel_j,ce,expected=409)
        rpc('/jobs/'+cancel_j+'/heartbeat',ce,409)
        rpc('/jobs/'+cancel_j+'/preview',{**ce,'seq':1,'delta':'late'},409)
        race_s=session(student);race_j=enqueue(student,race_s)['jobId'];rc=claimed(race_j,worker);race_execution=execution(rc,worker);gate=threading.Barrier(2)
        def race_result():gate.wait();return result(race_j,race_execution,expected=(200,409))
        def race_cancel():gate.wait();return twin.call('POST','/ai/jobs/'+race_j+'/cancel')[1]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            rf,cf=pool.submit(race_result),pool.submit(race_cancel);rf.result();cancel_outcome=cf.result()
        assert job(student,race_j)['status']==cancel_outcome['status']
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+race_j+"' AND role='ASSISTANT'")==('1' if cancel_outcome['status']=='SUCCEEDED' else '0')
        ds=session(student);dj=enqueue(student,ds)['jobId'];dc=claimed(dj,worker);de=execution(dc,worker)
        student.call('DELETE','/ai/sessions/'+ds,expected=202)
        student.call('GET','/ai/sessions/'+ds,expected=404);student.call('GET','/ai/jobs/'+dj,expected=404)
        result(dj,de,expected=409);rpc('/jobs/'+dj+'/heartbeat',de,409);rpc('/jobs/'+dj+'/claim',{'workerId':worker},204)
        wait(lambda:env.sql("SELECT status FROM aichat.ai_cleanup WHERE session_id='"+ds+"'")=='DONE')
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='"+ds+"'")=='0'
        assert env.sql("SELECT count(*) FROM aichat.ai_tombstones WHERE session_id='"+ds+"'")=='1'
        student.call('DELETE','/ai/sessions/'+ds,expected=202)
        print('PASS JOB-05/06: cancellation first rejects late write, success first stays terminal, delete tombstone/cleanup blocks revival',flush=True)

        ss=session(student);sj=enqueue(student,ss)['jobId'];sc=claimed(sj,worker);se=execution(sc,worker)
        env.sql("UPDATE aichat.ai_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id='"+sj+"'")
        result(sj,se,expected=409);wait(lambda:state(sj,'RETRY_WAIT'))
        env.sql("UPDATE aichat.ai_jobs SET available_at=clock_timestamp()-interval '1 second' WHERE id='"+sj+"'")
        new_worker=str(uuid.uuid4());nc=claimed(sj,new_worker);ne=execution(nc,new_worker)
        assert nc['attempt']==2 and nc['fence']>sc['fence']
        result(sj,se,expected=409);rpc('/jobs/'+sj+'/preview',{**se,'seq':1,'delta':'stale'},409);result(sj,ne)
        failure_s=session(student);failure_j=enqueue(student,failure_s)['jobId']
        for index in range(3):
            if index:env.sql("UPDATE aichat.ai_jobs SET available_at=clock_timestamp()-interval '1 second' WHERE id='"+failure_j+"'")
            fc=claimed(failure_j,worker);fe=execution(fc,worker)
            rpc('/jobs/'+failure_j+'/failure',{**fe,'errorCode':'MODEL_UNAVAILABLE'},204)
            assert state(failure_j,'FAILED' if index==2 else 'RETRY_WAIT')
        wait(lambda:env.sql("SELECT count(*) FROM aichat.ai_dead_letters WHERE job_id='"+failure_j+"' AND published_at IS NOT NULL")=='1')
        deadline_j=enqueue(student,session(student))['jobId'];env.sql("UPDATE aichat.ai_jobs SET deadline_at=clock_timestamp()-interval '1 second' WHERE id='"+deadline_j+"'")
        wait(lambda:state(deadline_j,'FAILED'))
        print('PASS JOB-03/07: expired lease/fence, backoff, max attempts/deadline and durable DLQ',flush=True)

        env.redis('redis','ACL','SETUSER','default','-xadd');xadd_blocked=True
        queue_j=enqueue(student,session(student))['jobId']
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+queue_j+"'")=='1'
        env.redis('redis','ACL','SETUSER','default','+xadd');xadd_blocked=False
        old_entry=wait(lambda:entries(queue_j))[0][0];env.redis('redis','XDEL','tutor:ai:jobs',old_entry)
        env.sql("UPDATE aichat.ai_outbox_events SET published_at=clock_timestamp()-interval '31 seconds',status='SENT' WHERE turn_id='"+queue_j+"' AND type='AI_TURN_REQUESTED'")
        wait(lambda:entries(queue_j));student.call('POST','/ai/jobs/'+queue_j+'/cancel')
        print('PASS JOB-01/07: XADD outage preserves DB source and missing owned queue entry is republished',flush=True)

        override.parent.mkdir(parents=True,exist_ok=True)
        override.write_text('services:\n  ai-worker:\n    environment:\n      OLLAMA_URL: http://ai-service:11435\n      AI_MODEL_TIMEOUT_SECONDS: "8"\n',encoding='utf-8')
        env.COMPOSE+=['-f',str(override)];changed=True
        env.command('exec','-T','-d','ai-service','python','-c',(ROOT/'scripts/fixtures/ollama_async_stub.py').read_text(encoding='utf-8'))
        wait(lambda:control('status'));control('reset')
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        ws=chat.Stomp(student.access);ws.subscribe()
        stream_s=session(student);first=enqueue(student,stream_s,'[hold] 가상 스트리밍 질문')['jobId']
        wait(lambda:control('status')['entered'])
        packet=ws.event(first);assert packet['type']=='AI_PREVIEW'
        assert state(first,'RUNNING')
        second=enqueue(student,stream_s,'다음 가상 질문')['jobId'];assert state(second,'QUEUED')
        student.call('POST','/ai/sessions/'+stream_s+'/close');control('release')
        wait(lambda:state(first,'SUCCEEDED'));wait(lambda:state(second,'SUCCEEDED'))
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='"+stream_s+"' AND role='ASSISTANT'")=='2'
        assert control('status')['maximum']==1
        print('PASS JOB-02/06/STREAM-01: actual worker streams provisional chunks and completes queued jobs in a closed thread',flush=True)

        control('reset');cancel_stream_s=session(student);cj=enqueue(student,cancel_stream_s,'[hold] 취소 가상 질문')['jobId']
        wait(lambda:control('status')['entered']);student.call('POST','/ai/jobs/'+cj+'/cancel');control('release')
        wait(lambda:not entries(cj))
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+cj+"' AND role='ASSISTANT'")=='0'
        control('reset');crash_s=session(student);crash=enqueue(student,crash_s,'[hold] worker crash 가상 질문')['jobId']
        wait(lambda:control('status')['entered']);env.command('kill','-s','SIGKILL','ai-worker')
        own_entries=entries(crash);assert own_entries
        env.sql("UPDATE aichat.ai_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id='"+crash+"'")
        wait(lambda:state(crash,'RETRY_WAIT'));env.sql("UPDATE aichat.ai_jobs SET available_at=clock_timestamp()-interval '1 second' WHERE id='"+crash+"'")
        env.redis('redis','XCLAIM','tutor:ai:jobs','ai-v1','fixture-'+uuid.uuid4().hex,'0',own_entries[0][0],'IDLE','70000')
        control('release');env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        wait(lambda:state(crash,'SUCCEEDED'));wait(lambda:not entries(crash))
        assert job(student,crash)['attempt']==2
        print('PASS JOB-03/05: streaming cancellation drops result and worker crash recovers PEL with a new attempt',flush=True)

        env.redis('redis','ACL','SETUSER','default','-xack');xack_blocked=True
        ackjob=enqueue(student,session(student))['jobId'];wait(lambda:state(ackjob,'SUCCEEDED'));wait(lambda:entries(ackjob))
        env.command('restart','ai-worker')
        for entry in entries(ackjob):env.redis('redis','XCLAIM','tutor:ai:jobs','ai-v1','fixture-'+uuid.uuid4().hex,'0',entry[0],'IDLE','70000')
        env.redis('redis','ACL','SETUSER','default','+xack');xack_blocked=False
        wait(lambda:not entries(ackjob))
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+ackjob+"' AND role='ASSISTANT'")=='1'
        print('PASS JOB-04: result commit before XACK failure/restart still stores one answer and drains pending',flush=True)

        delete_s=session(other);control('reset');delete_j=enqueue(other,delete_s,'[hold] 탈퇴 가상 질문')['jobId'];wait(lambda:control('status')['entered'])
        other.call('DELETE','/users/me',{'password':auth.PASSWORD},202);control('release')
        wait(lambda:env.sql("SELECT status FROM aichat.ai_sessions WHERE id='"+delete_s+"'")=='DELETED')
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='"+delete_s+"'")=='0'
        logs=env.command('logs','--no-color','backend','ai-worker','ai-service','postgres','frontend')
        assert all(value not in logs for value in [auth.PREFIX,auth.PASSWORD,student.access,other.access,teacher.access,*TOKENS])
        assert env.sql("SELECT has_table_privilege('tutor_ai','aichat.ai_messages','SELECT')")=='f'
        print('PASS SECURITY/JOB-06: account cleanup, worker isolation and no fixture/token/body logging',flush=True)
    finally:
        if xadd_blocked:env.redis('redis','ACL','SETUSER','default','+xadd')
        if xack_blocked:env.redis('redis','ACL','SETUSER','default','+xack')
        for ws in chat.SOCKETS:ws.close()
        env.command('stop','ai-worker')
        env.sql('DROP TRIGGER IF EXISTS '+fault+' ON aichat.ai_outbox_events; DROP FUNCTION IF EXISTS aichat.'+fault+'()')
        if SESSIONS:
            for session_id in SESSIONS:
                own=[key for key in env.redis('checkpoint-redis','KEYS','*:'+session_id+'-*').splitlines() if key]
                if own:env.redis('checkpoint-redis','DEL',*own)
            ids="'"+"','".join(SESSIONS)+"'"
            env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_job=NULL,active_turn=NULL WHERE id IN ('+ids+'); DELETE FROM aichat.ai_dead_letters WHERE job_id IN (SELECT id FROM aichat.ai_jobs WHERE session_id IN ('+ids+')); DELETE FROM aichat.ai_outbox_events WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_messages WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_jobs WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_turns WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_tombstones WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_cleanup WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_sessions WHERE id IN ('+ids+'); COMMIT')
        for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'";env.sql('DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
        if auth.INVITE_IDS:env.sql("DELETE FROM identity.teacher_signup_invitations WHERE id IN ('"+"','".join(auth.INVITE_IDS)+"')")
        env.COMPOSE[:]=original
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        if changed:
            env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service');override.unlink(missing_ok=True)

        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','memory-worker')


if __name__=='__main__':main()
