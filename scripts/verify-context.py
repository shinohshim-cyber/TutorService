"""Actual source/head/event atomicity and context invalidation; synthetic data only."""
import concurrent.futures
import hashlib
import importlib.util
import json
from pathlib import Path
import threading
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('memory_checks',ROOT/'scripts/verify-memory.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
j,env,auth=m.j,m.env,m.auth


def count(s,table,where='true'):
    return int(env.sql("SELECT count(*) FROM aichat."+table+" WHERE session_id='"+s+"' AND "+where))


def main():
    student,other=auth.Client(),auth.Client();original=list(env.COMPOSE)
    override=env.OUTPUT_ROOT/'context-verification/compose.stub.yml';changed=False
    fault='context_fixture_'+uuid.uuid4().hex
    try:        env.command('stop','memory-worker')

        env.command('stop','ai-worker')
        email=auth.email('context');auth.signup(student,email);student.login(email)
        oe=auth.email('context-other');auth.signup(other,oe);other.login(oe)
        s=j.session(student)
        j.enqueue(student,s,'a'*1601,expected=413)
        assert count(s,'ai_jobs')==0
        for n in range(1,8):
            question='목표는 분수의 통분을 이해하는 것입니다. 아직 약분이 어렵나요?' if n==1 else f'가상 개념 질문{n}?'
            job,e=m.claim(student,s,question)
            loaded=m.memory(job,e)
            assert len(loaded['history'])<=8 and loaded['estimatedTokens']<=2560
            if n==7:assert '목표' in loaded['summary'] and '약분' in loaded['summary']
            answer=f'가상 설명{n}입니다. 분모를 같게 맞추어 계산합니다.'
            saved=m.memory(job,e,answer)
            data={**e,'body':answer,'resultHash':hashlib.sha256(answer.encode()).hexdigest(),**saved}
            if n==6:
                assert count(s,'ai_context_events')==count(s,'ai_extraction_reservations')==0
                env.sql("CREATE FUNCTION aichat."+fault+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.turn_id='"+job+"'::uuid AND NEW.type='AI_TURN_SUCCEEDED' THEN RAISE EXCEPTION 'synthetic context rollback'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+fault+" BEFORE INSERT ON aichat.ai_outbox_events FOR EACH ROW EXECUTE FUNCTION aichat."+fault+'()')
                try:
                    j.rpc('/jobs/'+job+'/result',data,503)
                    assert j.state(job,'RUNNING') and count(s,'ai_context_events')==count(s,'ai_extraction_reservations')==0
                    assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+job+"' AND role='ASSISTANT'")=='0'
                finally:env.sql('DROP TRIGGER '+fault+' ON aichat.ai_outbox_events; DROP FUNCTION aichat.'+fault+'()')
            j.rpc('/jobs/'+job+'/result',data)
            before=count(s,'ai_context_events');j.rpc('/jobs/'+job+'/result',data);assert count(s,'ai_context_events')==before
        assert count(s,'ai_context_events',"kind='COMPRESSED' AND valid")>0
        assert count(s,'ai_extraction_reservations',"status='RESERVED'")>0
        print('PASS CTX-01: bounded ten-message state, rolling source summary and atomic/idempotent event/reservation',flush=True)

        corr,ce=m.claim(student,s,'정정: 목표는 함수의 그래프입니다.')
        loaded=m.memory(corr,ce);assert loaded['history']==[] and loaded['summary']==''
        m.complete(corr,ce,'함수의 그래프를 배우겠습니다.')
        assert count(s,'ai_context_events',"kind='COMPRESSED' AND valid")==0
        assert count(s,'ai_extraction_reservations',"status='RESERVED'")==0
        pending,pe=m.claim(student,s,'새 목표를 이어 주세요')
        loaded=m.memory(pending,pe);assert '분수' not in json.dumps(loaded,ensure_ascii=False)
        assert '함수' in json.dumps(loaded,ensure_ascii=False)
        m.memory(pending,pe,'삭제 전 가상 후보')
        other.call('DELETE','/ai/sessions/'+s+'/context',expected=404)
        student.call('DELETE','/ai/sessions/'+s+'/context',expected=202)
        m.direct_stale(pending,pe);j.wait(lambda:not m.keys(s))
        fresh,fe=m.claim(student,s);assert m.memory(fresh,fe)['history']==[]
        assert student.call('GET','/ai/sessions/'+s+'/messages')[1]['items']
        student.call('POST','/ai/jobs/'+fresh+'/cancel')
        print('PASS CTX-02: correction invalidates old summary/reservations; owner reset blocks stale writers and retains raw history',flush=True)

        r,re=m.claim(student,s);saved=m.memory(r,re,'경합 가상 답변')
        data={**re,'body':'경합 가상 답변','resultHash':hashlib.sha256('경합 가상 답변'.encode()).hexdigest(),**saved}
        barrier=threading.Barrier(2)
        def result():barrier.wait();return j.rpc('/jobs/'+r+'/result',data,(200,409))
        def reset():barrier.wait();return student.call('DELETE','/ai/sessions/'+s+'/context',expected=202)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(result),pool.submit(reset)]
            for f in futures:f.result()
        j.wait(lambda:not m.keys(s));assert count(s,'ai_extraction_reservations',"status='RESERVED'")==0
        print('PASS CTX-02: result/reset barrier cannot revive summary/head or extraction reservation',flush=True)

        failed_correction,failed_e=m.claim(student,s,'정정: 이전 기억을 사용하지 마세요.')
        student.call('POST','/ai/jobs/'+failed_correction+'/cancel')
        after_cancel,after_e=m.claim(student,s,'새 질문입니다.')
        assert m.memory(after_cancel,after_e)['history']==[] and m.memory(after_cancel,after_e)['summary']==''
        student.call('POST','/ai/jobs/'+after_cancel+'/cancel')

        ds=j.session(other)
        for n in range(1,7):
            job,e=m.claim(other,ds,'목표는 소수 이해입니다.' if n==1 else '가상 질문?');m.complete(job,e,'가상 개념 설명입니다.')
        assert count(ds,'ai_extraction_reservations',"status='RESERVED'")>0
        other.call('DELETE','/ai/sessions/'+ds,expected=202)
        j.wait(lambda:not m.keys(ds));assert count(ds,'ai_extraction_reservations',"status='RESERVED'")==0
        fs=j.session(other)
        for n in range(2):
            job,e=m.claim(other,fs,'목표는 '+'가'*350);m.complete(job,e,'가상 답변')
        assert count(fs,'ai_context_events',"kind='FALLBACK'")>0 and count(fs,'ai_extraction_reservations')==0
        print('PASS CTX-01/02: session deletion invalidates lineage; unfaithful oversized summary falls back without extraction',flush=True)

        override.parent.mkdir(parents=True,exist_ok=True)
        override.write_text('services:\n  ai-worker:\n    environment:\n      OLLAMA_URL: http://ai-service:11435\n      AI_MODEL_TIMEOUT_SECONDS: "8"\n',encoding='utf-8')
        env.COMPOSE+=['-f',str(override)];changed=True
        env.command('exec','-T','-d','ai-service','python','-c',(ROOT/'scripts/fixtures/ollama_async_stub.py').read_text(encoding='utf-8'))
        j.wait(lambda:j.control('status'))
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        us=j.session(other);uj=j.enqueue(other,us,'[usage-overflow] 가상 사용량 오류')['jobId']
        j.wait(lambda:j.state(uj,'FAILED'))
        assert j.job(other,uj)['errorCode']=='CONTEXT_LIMIT' and j.job(other,uj)['attempt']==1
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE turn_id='"+uj+"' AND role='ASSISTANT'")=='0'
        print('PASS CTX-01: actual worker rejects provider usage overrun before answer/head acceptance, without retry loop',flush=True)
    finally:
        env.command('stop','ai-worker')
        env.sql('DROP TRIGGER IF EXISTS '+fault+' ON aichat.ai_outbox_events; DROP FUNCTION IF EXISTS aichat.'+fault+'()')
        for s in j.SESSIONS:
            own=m.keys(s)
            if own:env.redis('checkpoint-redis','DEL',*own)
        if j.SESSIONS:
            ids="'"+"','".join(j.SESSIONS)+"'"
            env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_job=NULL,active_turn=NULL WHERE id IN ('+ids+'); DELETE FROM aichat.ai_dead_letters WHERE job_id IN (SELECT id FROM aichat.ai_jobs WHERE session_id IN ('+ids+')); DELETE FROM aichat.ai_outbox_events WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_messages WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_jobs WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_turns WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_tombstones WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_cleanup WHERE session_id IN ('+ids+'); DELETE FROM aichat.ai_sessions WHERE id IN ('+ids+'); COMMIT')
        for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'";env.sql('DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
        env.COMPOSE[:]=original
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker')
        if changed:env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service');override.unlink(missing_ok=True)


        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','memory-worker')


if __name__=='__main__':main()
