"""Real PG/HTTP and Playwright integrated workspace; owned synthetic fixtures only."""
import argparse,importlib.util,json,os,subprocess,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('graph_checks',ROOT/'scripts/verify-graph.py');g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
env,auth,j,q,v=g.env,g.auth,g.j,g.q,g.v
OUTPUT=ROOT/'outputs/ui-verification';FIXTURE=OUTPUT/'fixture.json'


def cleanup():
    if not auth.USER_IDS:return
    ids="'"+"','".join(auth.USER_IDS)+"'"
    j.SESSIONS[:]=env.sql('SELECT id FROM aichat.ai_sessions WHERE student_id IN ('+ids+')').splitlines()
    v.DOCS[:]=env.sql('SELECT id FROM rag.documents WHERE owner_id IN ('+ids+')').splitlines()
    rooms='SELECT id FROM chat.chat_rooms WHERE teacher_id IN ('+ids+') OR student_id IN ('+ids+')'
    env.sql('BEGIN; SELECT id FROM common.outbox_events WHERE room_id IN ('+rooms+') FOR UPDATE; DELETE FROM common.notifications WHERE room_id IN ('+rooms+'); DELETE FROM common.processed_events WHERE event_id IN (SELECT id FROM common.outbox_events WHERE room_id IN ('+rooms+')); DELETE FROM common.outbox_events WHERE room_id IN ('+rooms+'); DELETE FROM chat.chat_messages WHERE room_id IN ('+rooms+'); DELETE FROM chat.chat_members WHERE room_id IN ('+rooms+'); DELETE FROM chat.chat_rooms WHERE id IN ('+rooms+'); DELETE FROM identity.teacher_student_relations WHERE teacher_id IN ('+ids+') OR student_id IN ('+ids+'); DELETE FROM identity.relationship_invitations WHERE sender_id IN ('+ids+') OR recipient_id IN ('+ids+'); COMMIT')
    for user in auth.USER_IDS:env.redis('redis','DEL','tutor:presence:'+user)
    g.cleanup()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--test-file',choices=['security.spec.ts','workspace.spec.ts']);args=parser.parse_args()
    OUTPUT.mkdir(parents=True,exist_ok=True);original=list(env.COMPOSE);changed=False
    override=OUTPUT/'compose.stub.yml';c,t,o=auth.Client(),auth.Client(),auth.Client()
    try:
        env.command('stop','ai-worker','memory-worker')
        se=auth.email('ui-student');student=auth.signup(c,se);c.login(se)
        te=auth.email('ui-teacher');teacher=auth.signup(t,te,requestedRole='TEACHER',teacherInvitationToken=auth.invitation(te));t.login(te)
        oe=auth.email('ui-other');other=auth.signup(o,oe);o.login(oe)
        invitation=t.call('POST','/relationships/invitations',{'recipientId':student['id']},201)[1];c.call('POST','/relationships/invitations/'+invitation['id']+'/accept')
        empty=c.call('GET','/learning/overview')[1];assert empty['sessions']['total']==0 and len(empty['activity'])==7
        t.call('GET','/learning/overview',expected=403);auth.Client().call('GET','/learning/overview',expected=401)
        c.call('GET','/learning/overview?studentId='+other['id'],expected=400)
        # More than the default 30-row session page, without modifying the public rate limit.
        env.sql("INSERT INTO aichat.ai_sessions(id,thread_id,student_id,title,status) SELECT gen_random_uuid(),gen_random_uuid(),'"+student['id']+"','집계 검증용 상담','OPEN' FROM generate_series(1,32)")
        source=j.session(c);q.extract(c,source,'통분이 어려워요.',kind='WEAKNESS');g.projected('STUDENT',student['id'])
        foreign=j.session(o);q.extract(o,foreign,'목표는 함수 이해입니다.');g.projected('STUDENT',other['id'])
        env.sql("UPDATE aichat.ai_jobs SET created_at=(((clock_timestamp() AT TIME ZONE 'Asia/Seoul')::date-1)::timestamp+interval '23 hours 59 minutes') AT TIME ZONE 'Asia/Seoul' WHERE session_id='"+source+"'")
        before=c.call('GET','/learning/overview')[1];assert before['sessions']['total']==33 and len(c.call('GET','/ai/sessions')[1]['items'])==30
        removed=env.sql("SELECT id FROM aichat.ai_sessions WHERE student_id='"+student['id']+"' AND status='OPEN' ORDER BY id LIMIT 1")
        c.call('DELETE','/ai/sessions/'+removed,expected=202)
        before=c.call('GET','/learning/overview')[1];assert before['sessions']['total']==32
        assert before['activity'][-2]['questions']==1 and before['activity'][-1]['questions']==0
        assert before['memories']==[{'type':'WEAKNESS','status':'ACTIVE','count':1}]
        assert len(before['observations']['items'])==1 and before['observations']['items'][0]['conceptId']=='common-denominator'
        assert before['observationsPending'] is False
        env.sql("BEGIN; SELECT rag.graph_mark('STUDENT','"+student['id']+"'); UPDATE rag.graph_scopes SET available_at=clock_timestamp()+interval '2 minutes' WHERE scope_key='STUDENT:"+student['id']+"'; COMMIT")
        try:assert c.call('GET','/learning/overview')[1]['observationsPending'] is True
        finally:env.sql("UPDATE rag.graph_scopes SET available_at=clock_timestamp() WHERE scope_key='STUDENT:"+student['id']+"'")
        g.projected('STUDENT',student['id'])
        assert o.call('GET','/learning/overview')[1]['sessions']['total']==1
        assert '통분이 어려워요.' not in json.dumps(before,ensure_ascii=False) and se not in json.dumps(before)
        print('PASS UI API: student/teacher/foreign scope, no text/email, aggregate beyond page30, KST day boundary and valid observation provenance',flush=True)
        override.write_text('services:\n  ai-service:\n    environment:\n      RAG_OLLAMA_URL: http://ai-service:11436\n  ai-worker:\n    environment:\n      OLLAMA_URL: http://ai-service:11436\n',encoding='utf-8')
        env.COMPOSE+=['-f',str(override)];changed=True
        env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service')
        env.command('exec','-T','-d','ai-service','python','-c',(ROOT/'scripts/fixtures/ollama_rag_stub.py').read_text('utf-8'));j.wait(lambda:v.control('status'))
        env.command('up','-d','--no-deps','--wait','--wait-timeout','120','ai-worker','memory-worker')
        data={'studentEmail':se,'teacherEmail':te,'otherEmail':oe,'password':auth.PASSWORD,'studentId':student['id'],'sourceSession':source,'memoryId':before['observations']['items'][0]['memoryId'],'families':[]}
        FIXTURE.write_text(json.dumps(data),encoding='utf-8')
        result=subprocess.run(['npx.cmd' if os.name=='nt' else 'npx','playwright','test']+([args.test_file] if args.test_file else []),cwd=ROOT/'frontend')
        assert result.returncode==0,'Playwright workspace journey failed'
        after=c.call('GET','/learning/overview')[1]
        if args.test_file!='security.spec.ts':assert after['observations']['items']==[]
        print('PASS UI security: account-transition regression' if args.test_file=='security.spec.ts' else 'PASS UI: updated personal analysis reflects memory deletion; UI, keyboard and accessibility checks complete',flush=True)
    finally:
        env.command('stop','ai-worker','memory-worker')
        if FIXTURE.exists():
            for family in json.loads(FIXTURE.read_text('utf-8')).get('families',[]):
                uuid.UUID(family);auth.FAMILIES.add(family)
        try:cleanup()
        finally:
            FIXTURE.unlink(missing_ok=True);env.COMPOSE[:]=original
            if changed:env.command('up','-d','--no-deps','--force-recreate','--wait','--wait-timeout','120','ai-service');override.unlink(missing_ok=True)
            env.command('up','-d','--no-deps','--wait','--wait-timeout','120','backend','ai-worker','memory-worker')
        print('PASS UI cleanup: owned fixtures/checkpoints removed; actual model services restored',flush=True)


if __name__=='__main__':main()
