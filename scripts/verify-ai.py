"""AI basic synchronous integration using private deterministic Ollama fixtures.

Temporarily recreates only this project's ai-service with a loopback stub URL.
Restores its real configuration and removes only generated UUID rows in finally.
Use --live to run an additional real Ollama Korean question separately.
"""
import argparse
import concurrent.futures
import importlib.util
import json
import re
from pathlib import Path
import time
import uuid
import urllib.request

spec = importlib.util.spec_from_file_location('auth_fixture', Path(__file__).with_name('verify-auth.py'))
auth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)
env = auth.env
ROOT = Path(__file__).resolve().parents[1]
SESSIONS = []

def client():
    c = auth.Client()
    original = c.opener.open
    c.opener.open = lambda req, timeout=15: original(req, timeout=120)
    return c

def session(c):
    _, s = c.call('POST', '/ai/sessions', {'title': '가상 분수 상담'}, 201)
    SESSIONS.append(s['id'])
    return s

def control(path):
    return json.loads(env.command('exec', '-T', 'ai-service', 'python', '-c', "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:11435/control/" + path + "',timeout=2).read().decode())"))

def wait_entered():
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if control('status')['entered']:
            return
        time.sleep(.05)
    raise AssertionError('Controlled model call did not start')

def main():
    args = argparse.ArgumentParser()
    args.add_argument('--live', action='store_true')
    live = args.parse_args().live
    student, other, teacher, twin = client(), client(), client(), client()
    override = ROOT / 'outputs/ai-verification/compose.stub.yml'
    original_compose = list(env.COMPOSE)
    overridden = False
    fault_name = 'ai_fixture_' + uuid.uuid4().hex
    try:
        address = auth.email('ai-student')
        student_profile = auth.signup(student, address)
        student.login(address)
        twin.login(address)
        other_address = auth.email('ai-other')
        auth.signup(other, other_address)
        other.login(other_address)
        teacher_address = auth.email('ai-teacher')
        auth.signup(teacher, teacher_address, requestedRole='TEACHER', teacherInvitationToken=auth.invitation(teacher_address))
        teacher.login(teacher_address)
        teacher.call('POST', '/ai/sessions', {}, 403)
        teacher.call('GET', '/ai/sessions', expected=403)
        student.call('POST', '/ai/sessions', {'threadId': str(uuid.uuid4())}, 400)
        s = session(student)
        sid = s['id']
        assert sid != s['threadId']
        other.call('GET', '/ai/sessions/' + sid, expected=404)
        other.call('GET', '/ai/sessions/' + sid + '/messages', expected=404)
        assert not other.call('GET', '/ai/sessions')[1]['items']
        print('PASS AI-01: student-only server session/thread and cross-student isolation', flush=True)

        if not live:
            override.parent.mkdir(parents=True, exist_ok=True)
            override.write_text('services:\n  ai-service:\n    environment:\n      OLLAMA_URL: http://127.0.0.1:11435\n      AI_MODEL_TIMEOUT_SECONDS: "5"\n', encoding='utf-8')
            env.COMPOSE += ['-f', str(override)]
            overridden = True
            env.command('up', '-d', '--no-deps', '--wait', '--wait-timeout', '120', 'ai-service')
            stub = (ROOT / 'scripts/fixtures/ollama_stub.py').read_text(encoding='utf-8')
            env.command('exec', '-T', '-d', 'ai-service', 'python', '-c', stub)
            control('reset')

            rollback_session = session(student)['id']
            env.sql("CREATE FUNCTION aichat." + fault_name + "() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.session_id='" + rollback_session + "'::uuid THEN RAISE EXCEPTION 'synthetic transaction fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER " + fault_name + " BEFORE INSERT ON aichat.ai_outbox_events FOR EACH ROW EXECUTE FUNCTION aichat." + fault_name + "()")
            try:
                student.call('POST', '/ai/sessions/' + rollback_session + '/turns', {'clientMessageId': str(uuid.uuid4()), 'body': '원자 저장 가상 질문'}, 503)
                assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='" + rollback_session + "'") == '0'
                assert env.sql("SELECT count(*) FROM aichat.ai_turns WHERE session_id='" + rollback_session + "'") == '0'
                assert env.sql("SELECT next_seq FROM aichat.ai_sessions WHERE id='" + rollback_session + "'") == '1'
            finally:
                env.sql('DROP TRIGGER IF EXISTS ' + fault_name + ' ON aichat.ai_outbox_events; DROP FUNCTION IF EXISTS aichat.' + fault_name + '()')
            print('PASS AI-01: question/turn/request outbox roll back atomically on DB fault', flush=True)

        question = {'clientMessageId': str(uuid.uuid4()), 'body': '1/2 + 1/4의 계산 방법을 한국어로 짧게 설명하고 최종 기약분수 결과도 적어 주세요.'}
        before = time.monotonic()
        _, answer = student.call('POST', '/ai/sessions/' + sid + '/turns', question)
        elapsed = round(time.monotonic() - before, 3)
        assert answer['status'] == 'SUCCEEDED' and len(answer['messages']) == 2
        assert answer['messages'][0]['role'] == 'USER' and answer['messages'][1]['role'] == 'ASSISTANT'
        if live:
            report = ROOT / 'outputs/ai-verification/live-answer.txt'
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(answer['messages'][1]['body'], encoding='utf-8')
        assert re.search(r'3\s*/\s*4|4분의\s*3|0\.75|\\(?:d?frac)\s*\{3\}\s*\{4\}', answer['messages'][1]['body']), 'Korean arithmetic fixture needs manual quality review'
        _, repeated = student.call('POST', '/ai/sessions/' + sid + '/turns', question)
        assert repeated['turnId'] == answer['turnId'] and repeated['messages'] == answer['messages']
        student.call('POST', '/ai/sessions/' + sid + '/turns', {**question, 'body': '다른 질문'}, 409)
        _, history = student.call('GET', '/ai/sessions/' + sid + '/messages?limit=1')
        assert history['hasMore']
        _, next_page = student.call('GET', '/ai/sessions/' + sid + '/messages?cursor=' + history['nextCursor'])
        assert next_page['items'][0]['role'] == 'ASSISTANT'
        other_session = session(student)
        student.call('GET', '/ai/sessions/' + other_session['id'] + '/messages?cursor=' + history['nextCursor'], expected=400)
        assert env.sql("SELECT count(*) FROM aichat.ai_outbox_events WHERE session_id='" + sid + "'") == '2'
        assert env.sql("SELECT has_table_privilege('tutor_ai','aichat.ai_messages','SELECT')") == 'f'
        assert env.sql("SELECT count(*) FROM common.outbox_events WHERE type NOT IN ('CHAT_MESSAGE','CHAT_READ')") == '0'
        print(('PASS LIVE' if live else 'PASS AI-01') + f': Korean answer, committed original/outbox, idempotency and cursor; elapsed={elapsed}s', flush=True)
        if live:
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=5) as response:
                running = json.load(response)['models']
            model = next(m for m in running if m['name'] == 'gemma4:e2b')
            assert model['context_length'] == 4096
            metrics = {'elapsedSeconds': elapsed, 'model': 'gemma4:e2b', 'digest': model['digest'], 'contextLength': model['context_length'], 'loadedBytes': model['size'], 'vramBytes': model['size_vram'], 'qualityArithmetic': True, 'answerBytes': len(answer['messages'][1]['body'].encode())}
            out = ROOT / 'outputs/ai-verification/live-result.json'
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(metrics), encoding='utf-8')
            print(json.dumps(metrics), flush=True)
            return

        for marker in ['[error]', '[empty]', '[timeout]']:
            req = {'clientMessageId': str(uuid.uuid4()), 'body': marker + ' 가상 질문'}
            student.call('POST', '/ai/sessions/' + sid + '/turns', req, 503)
            assert env.sql("SELECT status FROM aichat.ai_turns WHERE session_id='" + sid + "' AND client_message_id='" + req['clientMessageId'] + "'") == 'FAILED'
        print('PASS AI-01: model error/empty output/timeout sanitized and failed turn retained', flush=True)

        held = {'clientMessageId': str(uuid.uuid4()), 'body': '[hold] 가상 경합 질문'}
        control('reset')
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            future = pool.submit(student.call, 'POST', '/ai/sessions/' + sid + '/turns', held)
            wait_entered()
            twin.call('POST', '/ai/sessions/' + sid + '/turns', held, 409)
            twin.call('POST', '/ai/sessions/' + sid + '/turns', {**held, 'clientMessageId': str(uuid.uuid4())}, 409)
            # Close forbids new input while the existing generation can finish.
            twin.call('POST', '/ai/sessions/' + sid + '/close')
            control('release')
            future.result()
        student.call('POST', '/ai/sessions/' + sid + '/turns', {**held, 'clientMessageId': str(uuid.uuid4())}, 409)
        print('PASS AI-01: same-thread overlap rejected and closed session accepts its in-flight answer', flush=True)

        retry_session = other_session['id']
        retry = {'clientMessageId': str(uuid.uuid4()), 'body': '재시도 가상 질문'}
        env.command('stop', 'ai-service')
        try:
            student.call('POST', '/ai/sessions/' + retry_session + '/turns', retry, 503)
        finally:
            env.command('up', '-d', '--no-deps', '--wait', '--wait-timeout', '120', 'ai-service')
            env.command('exec', '-T', '-d', 'ai-service', 'python', '-c', stub)
            control('reset')
        student.call('POST', '/ai/sessions/' + retry_session + '/turns', retry)
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='" + retry_session + "'") == '2'
        print('PASS AI-01: unavailable service retry reuses question and produces one assistant', flush=True)

        stale_session = session(student)['id']
        stale = {'clientMessageId': str(uuid.uuid4()), 'body': '[hold] 오래된 실행 검증'}
        control('reset')
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            future = pool.submit(student.call, 'POST', '/ai/sessions/' + stale_session + '/turns', stale, 409)
            wait_entered()
            env.sql("UPDATE aichat.ai_sessions SET lease_until=now()-interval '1 second' WHERE id='" + stale_session + "'")
            twin.call('POST', '/ai/sessions/' + stale_session + '/turns', {'clientMessageId': str(uuid.uuid4()), 'body': '새 실행'}, 503)
            control('release')
            future.result()
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='" + stale_session + "' AND role='ASSISTANT'") == '0'
        print('PASS AI-01: expired lease and advanced fence reject a stale model response', flush=True)

        # Revoke account while generation is held; no late answer may commit.
        deletion_s = session(other)['id']
        control('reset')
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            future = pool.submit(other.call, 'POST', '/ai/sessions/' + deletion_s + '/turns', {'clientMessageId': str(uuid.uuid4()), 'body': '[hold] 삭제 경합'}, 401)
            wait_entered()
            deleting = client()
            deleting.login(other_address)
            deleting.call('DELETE', '/users/me', {'password': auth.PASSWORD}, 202)
            control('release')
            future.result()
        assert env.sql("SELECT count(*) FROM aichat.ai_messages WHERE session_id='" + deletion_s + "' AND role='ASSISTANT'") == '0'
        logs = env.command('logs', '--no-color', 'backend', 'ai-service', 'postgres')
        assert all(secret not in logs for secret in [auth.PREFIX, auth.PASSWORD, student.access, other.access, teacher.access])
        print('PASS AI-01: account deletion blocks late result and source/token logs remain private', flush=True)
    finally:
        env.sql('DROP TRIGGER IF EXISTS ' + fault_name + ' ON aichat.ai_outbox_events; DROP FUNCTION IF EXISTS aichat.' + fault_name + '()')
        if overridden:
            env.COMPOSE[:] = original_compose
            env.command('up', '-d', '--no-deps', '--wait', '--wait-timeout', '120', 'ai-service')
            override.unlink(missing_ok=True)
        if SESSIONS:
            ids = "'" + "','".join(SESSIONS) + "'"
            env.sql('BEGIN; UPDATE aichat.ai_sessions SET active_turn=NULL WHERE id IN (' + ids + '); DELETE FROM aichat.ai_outbox_events WHERE session_id IN (' + ids + '); DELETE FROM aichat.ai_messages WHERE session_id IN (' + ids + '); DELETE FROM aichat.ai_turns WHERE session_id IN (' + ids + '); DELETE FROM aichat.ai_sessions WHERE id IN (' + ids + '); COMMIT')
        for family in auth.FAMILIES:
            env.redis('redis', 'DEL', 'tutor:auth:family:' + family)
        if auth.USER_IDS:
            ids = "'" + "','".join(auth.USER_IDS) + "'"
            env.sql('DELETE FROM identity.account_deletions WHERE user_id IN (' + ids + '); DELETE FROM identity.users WHERE id IN (' + ids + ')')
        if auth.INVITE_IDS:
            env.sql("DELETE FROM identity.teacher_signup_invitations WHERE id IN ('" + "','".join(auth.INVITE_IDS) + "')")

if __name__ == '__main__':
    main()
