"""Phase6 uses real PG/Redis/Saver; fixtures and time shifts are owned UUIDs only."""
import concurrent.futures
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('jobs',ROOT/'scripts/verify-ai-async.py')
j=importlib.util.module_from_spec(spec);spec.loader.exec_module(j)
env,auth=j.env,j.auth


@contextmanager
def relocated_ai_service():
    """Reserve only the fixture's old address, forcing real DNS-based recovery."""
    def docker(*args):
        result=subprocess.run([env.DOCKER,*args],capture_output=True,text=True,timeout=90)
        if result.returncode:raise RuntimeError('AI restart fixture failed: '+args[0])
        return result.stdout.strip()
    identifier=env.command('ps','-q','ai-service')
    assert docker('inspect','--format','{{index .Config.Labels "com.docker.compose.project"}}',identifier)=='tutorservice'
    networks=json.loads(docker('inspect','--format','{{json .NetworkSettings.Networks}}',identifier))
    assert len(networks)==1
    network,details=next(iter(networks.items()));old_address=details['IPAddress']
    image=docker('inspect','--format','{{.Image}}',identifier)
    name='tutor-ai-dns-probe-'+uuid.uuid4().hex;created=False
    try:
        env.command('stop','ai-service')
        docker('create','--name',name,'--label','tutorservice.dns-probe='+name,
               '--network',network,'--ip',old_address,'--read-only','--cap-drop','ALL',
               '--security-opt','no-new-privileges','--memory','64m','--entrypoint','sleep',image,'180')
        created=True;docker('start',name)
        env.command('start','ai-service')
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-service')
        current=json.loads(docker('inspect','--format','{{json .NetworkSettings.Networks}}',identifier))
        assert current[network]['IPAddress']!=old_address, 'AI restart must exercise a changed address'
        yield
    finally:
        if created:
            assert docker('inspect','--format','{{index .Config.Labels "tutorservice.dns-probe"}}',name)==name
            docker('rm','-f',name)
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-service')


def keys(session):
    return [k for k in env.redis('checkpoint-redis','KEYS','*:'+session+'-*').splitlines() if k]


def memory(job,e,answer=None,expected=200):
    data=e if answer is None else {**e,'body':answer,'resultHash':hashlib.sha256(answer.encode()).hexdigest()}
    return j.rpc('/jobs/'+job+'/memory/'+('load' if answer is None else 'save'),data,expected)


def complete(job,e,answer):
    saved=memory(job,e,answer)
    j.rpc('/jobs/'+job+'/result',{**e,'body':answer,'resultHash':hashlib.sha256(answer.encode()).hexdigest(),**saved})
    return saved


def direct_stale(job,e):
    # Exercise the FastAPI DB guard directly, beyond Spring's first validation.
    code="""
import os,json,time,uuid,jwt,hashlib,urllib.request,urllib.error
payload=DATA
raw=json.dumps(payload).encode();now=int(time.time())
claims={'iss':'tutor-spring','aud':'tutor-ai','sub':'tutor-backend','scope':'tutor:memory','jti':str(uuid.uuid4()),'iat':now,'nbf':now,'exp':now+30,'bodyHash':hashlib.sha256(raw).hexdigest()}
token=jwt.encode(claims,bytes.fromhex(os.environ['AI_SERVICE_JWT_KEY']),algorithm='HS256')
req=urllib.request.Request('http://127.0.0.1:8000/internal/v1/ai/memory/JOB/save',data=raw,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
try:r=urllib.request.urlopen(req,timeout=15)
except urllib.error.HTTPError as error:r=error
print(r.code)
""".replace('DATA',repr({**e,'question':'폐기 가상 질문','answer':'폐기 가상 답변'})).replace('JOB',job)
    assert env.command('exec','-T','ai-service','python','-c',code)=='409'


def inspect_memory(session, action):
    code="""
import asyncio,os,uuid
from sqlalchemy import text
from app.services.memory import ShortMemory
async def main():
 memory=ShortMemory(os.environ['AI_DB_URL'],os.environ['CHECKPOINT_REDIS_PASSWORD'])
 try:
  await memory.setup()
  if 'ACTION'=='sweep':await memory.sweep_session(uuid.UUID('SESSION'))
  else:
   async with memory.engine.begin() as connection:
    scope=(await connection.execute(text('SELECT aichat.checkpoint_scope(:s)'),{'s':uuid.UUID('SESSION')})).scalar_one()
    before={key:await memory.redis.pttl(key) for key in await memory.keys('SESSION')}
    assert await memory.read(scope)
    for key,value in before.items():assert await memory.redis.pttl(key)<=value
  print('PASS')
 finally:await memory.close()
asyncio.run(main())
""".replace('SESSION',session).replace('ACTION',action)
    assert env.command('exec','-T','ai-service','python','-c',code)=='PASS'


def claim(student,session,question='가상 질문'):
    job=j.enqueue(student,session,question)['jobId'];worker=str(uuid.uuid4())
    return job,j.execution(j.claimed(job,worker),worker)


def main():
    c=auth.Client();blocked=False
    try:
        # A fresh JVM makes the first internal HTTP DNS lookup recent.
        env.command('restart','backend')
        env.command('up','-d','--no-deps','--wait','--wait-timeout','180','backend')
        env.command('stop','memory-worker')

        env.command('stop','ai-worker')
        email=auth.email('memory');auth.signup(c,email);c.login(email);twin=auth.Client();twin.login(email)
        s=j.session(c);job,e=claim(c,s)
        assert memory(job,e)['history']==[]
        candidate=memory(job,e,'기억할 가상 답변')
        assert env.sql("SELECT config IS NULL FROM aichat.ai_context_heads WHERE session_id='"+s+"'")=='t'
        actual=keys(s);assert actual
        assert {k.split(':')[0] for k in actual}=={'checkpoint','checkpoint_latest','checkpoint_write','write_keys_zset'}
        j.rpc('/jobs/'+job+'/result',{**e,'body':'다른 답변','resultHash':hashlib.sha256('다른 답변'.encode()).hexdigest(),**candidate},409)
        j.rpc('/jobs/'+job+'/result',{**e,'body':'기억할 가상 답변','resultHash':hashlib.sha256('기억할 가상 답변'.encode()).hexdigest(),**candidate})
        j.wait(lambda:all(86390 <= int(env.redis('checkpoint-redis','TTL',k)) <=86400 for k in keys(s)))
        print('PASS MEM-01: real AsyncRedisSaver JSON checkpoint/pointer, candidate isolation and atomic accepted head',flush=True)

        with relocated_ai_service():
            job2,e2=claim(c,s,'이전 가상 기억을 이어 주세요')
            history=memory(job2,e2)['history'];assert history==[{'role':'USER','content':'가상 질문'},{'role':'ASSISTANT','content':'기억할 가상 답변'}]
        print('PASS MEM-DNS: changed AI service IP restores accepted dialogue without HTTP retries',flush=True)
        assert all(env.redis('checkpoint-redis','TTL',k)=='-1' for k in keys(s))
        c.call('POST','/ai/jobs/'+job2+'/cancel')
        memory(job2,e2,'취소된 기억',409)
        j.wait(lambda:all(int(env.redis('checkpoint-redis','TTL',k))>86000 for k in keys(s)))
        print('PASS MEM-01/02: process restart restores accepted dialogue, active pin and cancellation retains prior head',flush=True)

        prior,prior_e=claim(c,s);barrier=threading.Barrier(2)
        def cancel_previous():barrier.wait();return twin.call('POST','/ai/jobs/'+prior+'/cancel')
        def enqueue_next():barrier.wait();return j.enqueue(c,s)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            cancelled=pool.submit(cancel_previous);registered=pool.submit(enqueue_next)
            cancelled.result();pending=registered.result()['jobId']
        inspect_memory(s,'sweep')
        assert all(env.redis('checkpoint-redis','TTL',k)=='-1' for k in keys(s))
        c.call('POST','/ai/jobs/'+pending+'/cancel')

        # Move only the fixture's absolute completion/expiry clocks, never sleep 24 hours.
        env.sql("UPDATE aichat.ai_context_heads SET completed_at=clock_timestamp()-interval '1 hour',expires_at=clock_timestamp()+interval '23 hours' WHERE session_id='"+s+"'")
        j.wait(lambda:all(82785 <= int(env.redis('checkpoint-redis','TTL',k)) <=82800 for k in keys(s)))
        before={k:int(env.redis('checkpoint-redis','PTTL',k)) for k in keys(s)}
        inspect_memory(s,'read')
        c.call('GET','/ai/sessions/'+s+'/messages')
        assert all(int(env.redis('checkpoint-redis','PTTL',k))<=v for k,v in before.items())
        # Enqueue races old expiry application; same row locks preserve the new pin.
        nextjob,nexte=claim(c,s)
        j.wait(lambda:all(env.redis('checkpoint-redis','TTL',k)=='-1' for k in keys(s)))
        assert memory(nextjob,nexte)['history']==history
        c.call('POST','/ai/jobs/'+nextjob+'/cancel')
        env.sql("UPDATE aichat.ai_context_heads SET expires_at=clock_timestamp()-interval '1 second' WHERE session_id='"+s+"'")
        j.wait(lambda:not keys(s))
        fresh,fe=claim(c,s);assert memory(fresh,fe)['history']==[]
        c.call('POST','/ai/jobs/'+fresh+'/cancel')
        print('PASS MEM-02: completion+24h absolute TTL, reads do not extend, active repin and expiry starts empty',flush=True)

        ds=j.session(c);dj,de=claim(c,ds);memory(dj,de,'삭제할 후보')
        c.call('DELETE','/ai/sessions/'+ds,expected=202)
        memory(dj,de,'늦은 쓰기',409);memory(dj,de,expected=409)
        direct_stale(dj,de)
        j.wait(lambda:not keys(ds))
        env.command('restart','ai-service');env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-service')
        memory(dj,de,'재시작 후 늦은 쓰기',409);assert not keys(ds)
        print('PASS MEM-03: tombstone blocks late saver writes/reads and removes related keys across restart',flush=True)

        rs=j.session(c);rj,re=claim(c,rs);memory(rj,re,'오래된 실행 후보')
        env.sql("UPDATE aichat.ai_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id='"+rj+"'")
        j.wait(lambda:j.state(rj,'RETRY_WAIT'));memory(rj,re,'오래된 fence',409)
        env.sql("UPDATE aichat.ai_jobs SET available_at=clock_timestamp()-interval '1 second' WHERE id='"+rj+"'")
        w=str(uuid.uuid4());new=j.execution(j.claimed(rj,w),w)
        assert new['fence']>re['fence'] and memory(rj,new)['history']==[]
        complete(rj,new,'새 실행의 정상 답변')
        memory(rj,re,'성공 후 오래된 쓰기',409)
        direct_stale(rj,re)
        print('PASS MEM-01/03: lease-expired attempt cannot write or promote, new attempt uses accepted state only',flush=True)

        race_s=j.session(c);race_job,race_e=claim(c,race_s)
        barrier=threading.Barrier(2)
        def save_race():barrier.wait();return memory(race_job,race_e,'삭제와 경합하는 가상 상태',expected=(200,409))
        def delete_race():barrier.wait();return c.call('DELETE','/ai/sessions/'+race_s,expected=202)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(save_race),pool.submit(delete_race)]
            for future in futures:future.result()
        j.wait(lambda:not keys(race_s));direct_stale(race_job,race_e)
        print('PASS MEM-03: concurrent saver/delete barrier leaves no readable or recreated checkpoint',flush=True)

        # Redis outage never weakens database cancellation/deletion authority.
        os=j.session(c);oj,oe=claim(c,os);memory(oj,oe,'장애 직전 후보')
        env.command('stop','checkpoint-redis');blocked=True
        before=env.sql("SELECT count(*) FROM aichat.ai_jobs WHERE session_id='"+os+"'")
        outage_start=time.monotonic()
        j.enqueue(c,os,expected=503)
        outage_seconds=time.monotonic()-outage_start
        assert outage_seconds<10, 'Redis outage must fail before the 15-second API client deadline'
        assert env.sql("SELECT count(*) FROM aichat.ai_jobs WHERE session_id='"+os+"'")==before
        print(f'PASS MEM-OUTAGE: enqueue rejected in {outage_seconds:.3f}s without registering an unpinned job',flush=True)
        c.call('DELETE','/ai/sessions/'+os,expected=202)
        env.command('up','-d','--wait','--wait-timeout','120','checkpoint-redis');blocked=False
        memory(oj,oe,'복구 후 오래된 쓰기',409);j.wait(lambda:not keys(os))
        j.wait(lambda:env.sql("SELECT status FROM aichat.ai_checkpoint_cleanup WHERE session_id='"+os+"'")=='DONE')
        assert env.sql("SELECT has_table_privilege('tutor_ai','aichat.ai_messages','SELECT')")=='f'
        print('PASS MEM-03/SECURITY: outage rejects unpinned enqueue, DB delete stays effective, restored keys are purged',flush=True)

        other=auth.Client();other_email=auth.email('memory-other');auth.signup(other,other_email);other.login(other_email)
        other.call('GET','/ai/jobs/'+job,expected=404)
        other_s=j.session(other);other_job,other_e=claim(other,other_s)
        assert memory(other_job,other_e)['history']==[]
        memory(other_job,other_e,'탈퇴할 가상 후보')
        other.call('DELETE','/users/me',{'password':auth.PASSWORD},202)
        direct_stale(other_job,other_e);j.wait(lambda:not keys(other_s))
        assert env.sql("SELECT has_table_privilege('tutor_ai','aichat.ai_jobs','UPDATE')")=='f'
        assert env.sql("SELECT NOT EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL aclexplode(p.proacl) a WHERE p.pronamespace='aichat'::regnamespace AND p.proname LIKE 'checkpoint_%' AND a.grantee=0 AND a.privilege_type='EXECUTE')")=='t'
        print('PASS MEM-01/03/SECURITY: student isolation, account deletion, restricted function privileges',flush=True)
    finally:
        if blocked:env.command('up','-d','--wait','--wait-timeout','120','checkpoint-redis')
        for s in j.SESSIONS:
            own=keys(s)
            if own:env.redis('checkpoint-redis','DEL',*own)
        if j.SESSIONS:
            ids="'"+"','".join(j.SESSIONS)+"'"
            env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_job=NULL,active_turn=NULL WHERE id IN ('+ids+'); DELETE FROM aichat.ai_dead_letters WHERE job_id IN (SELECT id FROM aichat.ai_jobs WHERE session_id IN ('+ids+')); DELETE FROM aichat.ai_outbox_events WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_messages WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_jobs WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_turns WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_tombstones WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_cleanup WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_sessions WHERE id IN ('+ids+'); COMMIT')
        for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'"
            env.sql('DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')


        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','memory-worker')


if __name__=='__main__':main()
