"""Real PostgreSQL/Redis/REST/STOMP checks, using only generated synthetic fixtures."""
import base64
import concurrent.futures
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import socket
import struct
import threading
import time
import urllib.error
import urllib.request
import uuid

spec = importlib.util.spec_from_file_location('auth_fixture', Path(__file__).with_name('verify-auth.py'))
auth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)
env = auth.env
MARKER = 'chat-fixture-' + uuid.uuid4().hex
SOCKETS = []

def wait_for(work, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = work()
        if result:
            return result
        threading.Event().wait(.15)
    raise AssertionError('Timed out waiting for verified state')

class Stomp:
    def __init__(self, token, origin=auth.ORIGIN, path='/ws', expect_open=True, expect_authenticated=True):
        self.s = socket.create_connection(('127.0.0.1', 5173), timeout=8)
        self.buffer = b''
        self.closed = False
        key = base64.b64encode(os.urandom(16)).decode()
        request = f'GET {path} HTTP/1.1\r\nHost: 127.0.0.1:5173\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: v12.stomp\r\nOrigin: {origin}\r\n\r\n'
        self.s.sendall(request.encode())
        response = b''
        while not response.endswith(b'\r\n\r\n') and len(response) < 16384:
            chunk = self.s.recv(1)
            if not chunk:
                break
            response += chunk
        if not expect_open:
            assert not response.startswith(b'HTTP/1.1 101'), 'Unauthorized handshake accepted'
            self.s.close()
            return
        assert response.startswith(b'HTTP/1.1 101'), 'WebSocket handshake failed'
        expected = base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
        assert expected in response, 'Invalid WebSocket accept'
        self.command('CONNECT', {'accept-version':'1.2','host':'localhost','heart-beat':'10000,10000','Authorization':'Bearer '+token})
        frame = self.receive(lambda f: f.startswith(('CONNECTED','ERROR')))
        if not expect_authenticated:
            assert frame.startswith('ERROR') and 'STOMP_REJECTED' in frame
            self.s.close()
            return
        assert frame.startswith('CONNECTED'), 'STOMP authentication failed'
        SOCKETS.append(self)

    def send_frame(self, data, opcode=1):
        mask = os.urandom(4)
        head = bytes([0x80|opcode])
        length = len(data)
        if length < 126:
            head += bytes([0x80|length])
        elif length < 65536:
            head += bytes([0x80|126])+struct.pack('!H',length)
        else:
            head += bytes([0x80|127])+struct.pack('!Q',length)
        self.s.sendall(head+mask+bytes(value ^ mask[i%4] for i,value in enumerate(data)))

    def command(self, name, headers=None, body=''):
        values = headers or {}
        self.send_frame((name+'\n'+''.join(k+':'+v+'\n' for k,v in values.items())+'\n'+body+'\0').encode())

    def exact(self, length):
        data = b''
        while len(data) < length:
            chunk = self.s.recv(length-len(data))
            if not chunk:
                self.closed = True
                raise EOFError('WebSocket closed')
            data += chunk
        return data

    def frame(self):
        first, second = self.exact(2)
        length = second & 127
        if length == 126:
            length = struct.unpack('!H', self.exact(2))[0]
        elif length == 127:
            length = struct.unpack('!Q', self.exact(8))[0]
        assert length <= 1024*1024, 'Unexpected frame size'
        mask = self.exact(4) if second & 128 else None
        data = self.exact(length)
        if mask:
            data = bytes(v ^ mask[i%4] for i,v in enumerate(data))
        opcode = first & 15
        if opcode == 8:
            self.closed = True
            raise EOFError('WebSocket closed')
        if opcode == 9:
            self.send_frame(data, 10)
            return b''
        return data if opcode in (0,1,2) else b''

    def receive(self, predicate=lambda f: True, timeout=10):
        deadline = time.monotonic()+timeout
        while time.monotonic() < deadline:
            self.buffer = self.buffer.lstrip(b'\n\r')
            if b'\0' in self.buffer:
                raw,self.buffer = self.buffer.split(b'\0',1)
                frame = raw.decode('utf-8')
                if predicate(frame):
                    return frame
                continue
            self.s.settimeout(max(.05,deadline-time.monotonic()))
            self.buffer += self.frame()
        raise TimeoutError('No matching STOMP frame')

    def subscribe(self, destination='/user/queue/events'):
        receipt = uuid.uuid4().hex
        self.command('SUBSCRIBE',{'id':uuid.uuid4().hex,'destination':destination,'ack':'auto','receipt':receipt})
        return self.receive(lambda f: f.startswith('ERROR') or ('receipt-id:'+receipt) in f)

    def event(self, message_id):
        def match(frame):
            return frame.startswith('MESSAGE') and message_id in frame
        frame = self.receive(match)
        return json.loads(frame.split('\n\n',1)[1])

    def rejected(self, command, headers):
        self.command(command,headers)
        try:
            frame = self.receive(lambda f:f.startswith('ERROR'), timeout=6)
            assert 'STOMP_REJECTED' in frame
        except EOFError:
            pass

    def close(self):
        try:
            self.s.close()
        finally:
            self.closed = True

def payload(text, reply=None, key=None):
    return {'clientMessageId':key or str(uuid.uuid4()),'body':text,'replyToId':reply}

def raw_post(client, path, data, barrier, method='POST'):
    request = urllib.request.Request(auth.BASE+path, data=json.dumps(data).encode(), method=method,headers={'Origin':auth.ORIGIN,'Content-Type':'application/json','Authorization':'Bearer '+client.access,'X-XSRF-TOKEN':client.csrf,'Cookie':'XSRF-TOKEN='+client.csrf})
    barrier.wait(timeout=10)
    try:
        with urllib.request.urlopen(request,timeout=15) as response:
            return response.status,json.load(response)
    except urllib.error.HTTPError as error:
        return error.code,json.load(error)

def relation(teacher, student):
    invite = teacher.call('POST','/relationships/invitations',{'recipientId':student['id']},201)[1]
    return invite['id']

def main():
    student, teacher, outsider = auth.Client(), auth.Client(), auth.Client()
    room_ids = []
    function = 'test_'+uuid.uuid4().hex
    trigger = 'rollback_'+uuid.uuid4().hex
    batch_function='batch_'+uuid.uuid4().hex;batch_trigger='batch_'+uuid.uuid4().hex
    xadd_blocked = False
    xack_blocked = False
    log_snapshots = []
    try:
        se,te,oe = auth.email('chat-student'),auth.email('chat-teacher'),auth.email('chat-outsider')
        s = auth.signup(student,se)
        t = auth.signup(teacher,te,requestedRole='TEACHER',teacherInvitationToken=auth.invitation(te))
        o = auth.signup(outsider,oe)
        student.login(se);teacher.login(te);outsider.login(oe)
        ri = relation(teacher,s)
        r = student.call('POST','/relationships/invitations/'+ri+'/accept')[1]
        student.csrf=student.call('GET','/auth/csrf')[1]['token'];teacher.csrf=teacher.call('GET','/auth/csrf')[1]['token']
        creation_barrier=threading.Barrier(2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            create_futures=[pool.submit(raw_post,client,'/chat/rooms',{'relationId':r['id']},creation_barrier) for client in [student,teacher]]
            created=[future.result() for future in create_futures]
        assert sorted(status for status,_ in created)==[200,201] and created[0][1]['id']==created[1][1]['id']
        room=created[0][1]
        rid = room['id'];room_ids.append(rid)
        assert teacher.call('POST','/chat/rooms',{'relationId':r['id']},200)[1]['id'] == rid
        outsider.call('POST','/chat/rooms',{'relationId':r['id']},404)
        outsider.call('GET','/chat/rooms/'+rid+'/messages',expected=404)
        print('PASS CHAT-01: active relation, unique room and participant scope', flush=True)

        receiver = Stomp(teacher.access);assert receiver.subscribe().startswith('RECEIPT')
        sender = Stomp(student.access);sender.subscribe()
        first = student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' first'))[1]
        student.call('POST','/chat/rooms/'+rid+'/messages',{**payload('forged'),'senderId':t['id']},400)
        event = receiver.event(first['id'])
        assert event['payload']['id'] == first['id']
        assert isinstance(event['payload']['createdAt'],str), 'WebSocket dates must use ISO-8601 strings'
        assert env.sql("SELECT count(*) FROM chat.chat_messages WHERE id='"+first['id']+"'") == '1'
        notifications = teacher.call('GET','/notifications')[1]['items']
        assert len(notifications) == 1
        outsider.call('PATCH','/notifications/'+notifications[0]['id']+'/read',expected=404)
        teacher.call('PATCH','/notifications/'+notifications[0]['id']+'/read',expected=204)
        print('PASS CHAT-02: committed REST message delivered through Outbox/Streams/STOMP and notification scope',flush=True)

        key = str(uuid.uuid4());data = payload(MARKER+' race',key=key)
        student.csrf = student.call('GET','/auth/csrf')[1]['token']
        barrier = threading.Barrier(2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(raw_post,student,'/chat/rooms/'+rid+'/messages',data,barrier) for _ in range(2)]
            result = [f.result() for f in futures]
        assert [status for status,_ in result] == [200,200] and result[0][1]['id'] == result[1][1]['id']
        student.call('POST','/chat/rooms/'+rid+'/messages',payload('conflict',key=key),409)
        student.call('POST','/chat/rooms/'+rid+'/messages',payload('reply',reply=first['id']))
        student.call('POST','/chat/rooms/'+rid+'/messages',payload('missing',reply=str(uuid.uuid4())),404)
        print('PASS CHAT-01: concurrent duplicate single original, payload conflict and reply validation',flush=True)

        second_invite = relation(teacher,o)
        second_relation = outsider.call('POST','/relationships/invitations/'+second_invite+'/accept')[1]
        second_room = teacher.call('POST','/chat/rooms',{'relationId':second_relation['id']},201)[1]
        room_ids.append(second_room['id'])
        foreign = outsider.call('POST','/chat/rooms/'+second_room['id']+'/messages',payload(MARKER+' foreign'))[1]
        student.call('POST','/chat/rooms/'+rid+'/messages',payload('wrong-room',reply=foreign['id']),404)
        other_cursor = teacher.call('GET','/chat/rooms/'+second_room['id']+'/messages')[1]['afterCursor']
        student.call('GET','/chat/rooms/'+rid+'/messages?afterCursor='+other_cursor,expected=400)

        ws_key = str(uuid.uuid4())
        sender.command('SEND',{'destination':'/app/chat/rooms/'+rid+'/messages','content-type':'application/json','user':t['id']},json.dumps(payload(MARKER+' stomp',reply=first['id'],key=ws_key)))
        ws_message = wait_for(lambda: env.sql("SELECT id FROM chat.chat_messages WHERE room_id='"+rid+"' AND client_message_id='"+ws_key+"'"))
        receiver.event(ws_message)
        assert env.sql("SELECT sender_id FROM chat.chat_messages WHERE id='"+ws_message+"'")==s['id']
        print('PASS CHAT-03: STOMP SEND shares authenticated storage service',flush=True)

        invalid = Stomp(student.access);invalid.rejected('SUBSCRIBE',{'id':'bad','destination':'/topic/all'})
        invalid = Stomp(student.access);invalid.rejected('SUBSCRIBE',{'id':'bad','destination':'/user/'+t['id']+'/queue/events'})
        invalid = Stomp(student.access);invalid.rejected('SEND',{'destination':'/queue/events'})
        Stomp(student.access,origin='https://attacker.example',expect_open=False)
        Stomp(student.access,path='/ws?token=forbidden',expect_open=False)
        Stomp('invalid-token',expect_authenticated=False)
        settings = dict(line.split('=',1) for line in (env.ROOT/'.env').read_text().splitlines() if line and not line.startswith('#') and '=' in line)
        stamp = int(time.time())
        encode = lambda data: base64.urlsafe_b64encode(json.dumps(data,separators=(',',':')).encode()).rstrip(b'=')
        header = encode({'alg':'HS256','kid':settings.get('AUTH_JWT_KID','local-v1')})
        claims = encode({'iss':'tutor-service','aud':['tutor-web'],'sub':s['id'],'jti':str(uuid.uuid4()),'sid':student.refresh_cookie()[:36],'ver':0,'iat':stamp-60,'nbf':stamp-60,'exp':stamp+3})
        signature = base64.urlsafe_b64encode(hmac.new(bytes.fromhex(settings['AUTH_JWT_KEY']),header+b'.'+claims,hashlib.sha256).digest()).rstrip(b'=')
        short_token = (header+b'.'+claims+b'.'+signature).decode()
        expiring = Stomp(short_token)
        try:
            expiring.receive(lambda frame:False,timeout=8)
        except EOFError:
            pass
        assert expiring.closed, 'Expired JWT connection remained open'
        print('PASS CHAT-03: broker destinations, other-user subscriptions and invalid handshake rejected',flush=True)

        page = teacher.call('GET','/chat/rooms/'+rid+'/messages?limit=2')[1]
        assert page['hasMore'] and len(page['items']) == 2
        previous = teacher.call('GET','/chat/rooms/'+rid+'/messages?beforeCursor='+page['beforeCursor']+'&limit=2')[1]
        assert all(m['roomSeq'] < page['items'][0]['roomSeq'] for m in previous['items'])
        tail = teacher.call('GET','/chat/rooms/'+rid+'/messages?afterCursor='+previous['afterCursor'])[1]
        assert {m['id'] for m in page['items']} <= {m['id'] for m in tail['items']}
        teacher.call('GET','/chat/rooms/'+rid+'/messages?beforeCursor=invalid',expected=400)
        teacher.call('GET','/chat/rooms/'+rid+'/messages?beforeCursor='+page['beforeCursor']+'&afterCursor='+page['afterCursor'],expected=400)
        maximum = page['items'][-1]['roomSeq']
        teacher.csrf=teacher.call('GET','/auth/csrf')[1]['token']
        read_barrier=threading.Barrier(2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            reads=[pool.submit(raw_post,teacher,'/chat/rooms/'+rid+'/read',{'lastReadSeq':value},read_barrier,'PATCH') for value in [maximum,1]]
            assert all(f.result()[0]==200 for f in reads)
        room_view = next(item for item in teacher.call('GET','/chat/rooms')[1]['items'] if item['id'] == rid)
        assert room_view['unreadCount'] == 0 and room_view['lastReadSeq'] == maximum
        teacher.call('PATCH','/chat/rooms/'+rid+'/read',{'lastReadSeq':maximum+100},400)
        print('PASS CHAT-04: signed cursor/history/recovery, read monotonicity and unread bounds',flush=True)

        # Fail only this synthetic room's Outbox insert, forcing the message transaction to roll back.
        env.sql("CREATE FUNCTION common."+function+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.room_id='"+rid+"'::uuid THEN RAISE EXCEPTION 'synthetic rollback'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+trigger+" BEFORE INSERT ON common.outbox_events FOR EACH ROW EXECUTE FUNCTION common."+function+"()")
        rollback_key = str(uuid.uuid4())
        student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' rollback',key=rollback_key),503)
        assert env.sql("SELECT count(*) FROM chat.chat_messages WHERE client_message_id='"+rollback_key+"'") == '0'
        env.sql('DROP TRIGGER '+trigger+' ON common.outbox_events; DROP FUNCTION common.'+function+'()')
        print('PASS CHAT-02: Outbox insertion failure rolls back message and sequence without delivery',flush=True)

        # Fail consumer bookkeeping after real delivery; the DB rollback must leave Redis unacknowledged.
        env.sql("CREATE SEQUENCE common."+batch_function+"; CREATE FUNCTION common."+batch_function+"() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF EXISTS(SELECT 1 FROM common.outbox_events WHERE id=NEW.event_id AND room_id='"+rid+"'::uuid) THEN PERFORM nextval('common."+batch_function+"'); RAISE EXCEPTION 'synthetic consumer rollback'; END IF; RETURN NEW; END $$; CREATE TRIGGER "+batch_trigger+" BEFORE INSERT ON common.processed_events FOR EACH ROW EXECUTE FUNCTION common."+batch_function+"()")
        try:
            a=student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' batch-a'))[1]
            b=student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' batch-b'))[1]
            wait_for(lambda:env.sql('SELECT is_called FROM common.'+batch_function)=='t')
            batch_ids="'"+a['id']+"','"+b['id']+"'"
            assert env.sql('SELECT count(*) FROM common.processed_events WHERE event_id IN (SELECT id FROM common.outbox_events WHERE message_id IN ('+batch_ids+'))')=='0'
            assert int(env.redis('redis','XPENDING','tutor:chat:events','chat-v1').splitlines()[0])>0
        finally:env.sql('DROP TRIGGER '+batch_trigger+' ON common.processed_events; DROP FUNCTION common.'+batch_function+'(); DROP SEQUENCE common.'+batch_function)
        for message in (a,b):receiver.event(message['id'])
        wait_for(lambda:env.sql('SELECT count(*) FROM common.processed_events WHERE event_id IN (SELECT id FROM common.outbox_events WHERE message_id IN ('+batch_ids+'))')=='2')
        assert env.sql('SELECT count(*) FROM common.notifications WHERE message_id IN ('+batch_ids+')')=='2'
        print('PASS CHAT batch: consumer rollback leaves pending entries; recovery commits2 processed events/notifications without duplicate originals',flush=True)

        env.redis('redis','ACL','SETUSER','default','-xadd');xadd_blocked=True
        delayed = student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' delayed'))[1]
        assert env.sql("SELECT status FROM common.outbox_events WHERE message_id='"+delayed['id']+"'") != 'DELIVERED'
        env.redis('redis','ACL','SETUSER','default','+xadd');xadd_blocked=False
        receiver.event(delayed['id'])
        wait_for(lambda: env.sql("SELECT status FROM common.outbox_events WHERE message_id='"+delayed['id']+"'") == 'DELIVERED')
        env.sql("UPDATE common.outbox_events SET status='PENDING',available_at=now() WHERE message_id='"+delayed['id']+"'")
        wait_for(lambda: env.sql("SELECT status='DELIVERED' AND attempts>=2 FROM common.outbox_events WHERE message_id='"+delayed['id']+"'") == 't')
        assert env.sql("SELECT count(*) FROM common.notifications WHERE message_id='"+delayed['id']+"'") == '1'
        print('PASS CHAT-02: XADD outage preserves committed source, retries and duplicate notification convergence',flush=True)

        env.redis('redis','ACL','SETUSER','default','-xack');xack_blocked=True
        pending_message = student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' pending'))[1]
        receiver.event(pending_message['id'])
        wait_for(lambda: int(env.redis('redis','XPENDING','tutor:chat:events','chat-v1').splitlines()[0]) > 0)
        log_snapshots.append(env.command('logs','--no-color','backend','postgres'))
        env.command('restart','backend')
        env.redis('redis','ACL','SETUSER','default','+xack');xack_blocked=False
        env.command('up','-d','--wait','--wait-timeout','180','backend')
        wait_for(lambda: env.redis('redis','XPENDING','tutor:chat:events','chat-v1').splitlines()[0] == '0')
        assert env.sql("SELECT count(*) FROM common.notifications WHERE message_id='"+pending_message['id']+"'") == '1'
        receiver.close();env.redis('redis','DEL','tutor:presence:'+t['id']);receiver=Stomp(teacher.access);receiver.subscribe()
        print('PASS CHAT-02: unacknowledged consumer work survives backend restart and remains idempotent',flush=True)

        status = student.call('GET','/presence?userIds='+t['id'])[1]
        assert status[0]['online']
        outsider.call('GET','/presence?userIds='+s['id'],expected=404)
        another = Stomp(teacher.access)
        receiver.close()
        assert student.call('GET','/presence?userIds='+t['id'])[1][0]['online']
        presence_key = 'tutor:presence:'+t['id']
        for connection in env.redis('redis','ZRANGE',presence_key,'0','-1').splitlines():
            env.redis('redis','ZADD',presence_key,'0',connection)
        assert not student.call('GET','/presence?userIds='+t['id'])[1][0]['online']
        another.close()
        offline = student.call('POST','/chat/rooms/'+rid+'/messages',payload(MARKER+' offline'))[1]
        history = teacher.call('GET','/chat/rooms/'+rid+'/messages?afterCursor='+page['afterCursor'])[1]
        assert offline['id'] in [m['id'] for m in history['items']]
        receiver = Stomp(teacher.access);receiver.subscribe()
        teacher.call('DELETE','/relationships/'+r['id'],expected=204)
        student.call('GET','/chat/rooms/'+rid+'/messages',expected=404)
        student.call('POST','/chat/rooms/'+rid+'/messages',payload('revoked'),404)
        try:
            receiver.receive(lambda frame:False,timeout=5)
        except EOFError:
            pass
        assert receiver.closed
        assert not student.call('GET','/chat/rooms')[1]['items']
        assert env.sql("SELECT count(*) FROM common.outbox_events WHERE room_id='"+rid+"' AND type NOT IN ('CHAT_MESSAGE','CHAT_READ')") == '0'
        assert env.sql("SELECT has_table_privilege('tutor_ai','chat.chat_messages','SELECT')") == 'f'
        logout_socket = Stomp(student.access)
        student.call('POST','/auth/logout',expected=204)
        try:
            logout_socket.receive(lambda frame:False,timeout=5)
        except EOFError:
            pass
        assert logout_socket.closed
        deletion_socket = Stomp(outsider.access)
        outsider.call('DELETE','/users/me',{'password':auth.PASSWORD},202)
        try:
            deletion_socket.receive(lambda frame:False,timeout=5)
        except EOFError:
            pass
        assert deletion_socket.closed
        logs = '\n'.join(log_snapshots+[env.command('logs','--no-color','backend','postgres','frontend')])
        assert all(value not in logs for value in [MARKER,auth.PREFIX,auth.PASSWORD,student.access,teacher.access,outsider.access,short_token])
        print('PASS CHAT-03/04/COM-01: presence scope, offline recovery, relation revocation closes WS and AI/log separation',flush=True)
    finally:
        if xadd_blocked:
            env.redis('redis','ACL','SETUSER','default','+xadd')
        if xack_blocked:
            env.redis('redis','ACL','SETUSER','default','+xack')
        for ws in SOCKETS:
            ws.close()
        env.sql('DROP TRIGGER IF EXISTS '+trigger+' ON common.outbox_events; DROP FUNCTION IF EXISTS common.'+function+'()')
        env.sql('DROP TRIGGER IF EXISTS '+batch_trigger+' ON common.processed_events; DROP FUNCTION IF EXISTS common.'+batch_function+'(); DROP SEQUENCE IF EXISTS common.'+batch_function)
        if room_ids:
            ids="'"+"','".join(room_ids)+"'"
            env.sql('BEGIN; SELECT id FROM common.outbox_events WHERE room_id IN ('+ids+') FOR UPDATE; DELETE FROM common.notifications WHERE room_id IN ('+ids+'); DELETE FROM common.processed_events WHERE event_id IN (SELECT id FROM common.outbox_events WHERE room_id IN ('+ids+')); DELETE FROM common.outbox_events WHERE room_id IN ('+ids+'); DELETE FROM chat.chat_messages WHERE room_id IN ('+ids+'); DELETE FROM chat.chat_members WHERE room_id IN ('+ids+'); DELETE FROM chat.chat_rooms WHERE id IN ('+ids+'); COMMIT')
        for family in auth.FAMILIES:
            env.redis('redis','DEL','tutor:auth:family:'+family)
        for identifier in auth.USER_IDS:
            env.redis('redis','DEL','tutor:presence:'+identifier)
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'"
            env.sql('DELETE FROM identity.teacher_student_relations WHERE teacher_id IN ('+ids+') OR student_id IN ('+ids+'); DELETE FROM identity.relationship_invitations WHERE sender_id IN ('+ids+') OR recipient_id IN ('+ids+'); DELETE FROM identity.account_deletions WHERE user_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
        if auth.INVITE_IDS:
            env.sql("DELETE FROM identity.teacher_signup_invitations WHERE id IN ('"+"','".join(auth.INVITE_IDS)+"')")

if __name__ == '__main__':
    main()
