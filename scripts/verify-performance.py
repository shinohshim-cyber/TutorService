"""50 real synthetic REST/STOMP actors; reports measurements, never claims an SLA."""
import argparse,concurrent.futures,importlib.util,json,math,re,threading,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('chat',ROOT/'scripts/verify-chat.py');chat=importlib.util.module_from_spec(spec);spec.loader.exec_module(chat)
auth,env=chat.auth,chat.env
OUT=ROOT/'outputs/performance';OUT.mkdir(parents=True,exist_ok=True)


def stats(values):
    values=sorted(values)
    return {'samples':len(values),'p50_ms':round(values[math.ceil(len(values)*.5)-1]*1000,2),'p95_ms':round(values[math.ceil(len(values)*.95)-1]*1000,2),'max_ms':round(max(values)*1000,2)}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--diagnostics',action='store_true');parser.add_argument('--label',default='chat');args=parser.parse_args()
    if not re.fullmatch('[a-z0-9-]{1,40}',args.label):raise SystemExit('Invalid measurement label')
    clients=[];rooms=[];sockets=[];results=[];heartbeat_stop=threading.Event()
    manifest=OUT/(auth.PREFIX+'-ownership.json')
    def remember():manifest.write_text(json.dumps({'prefix':auth.PREFIX,'users':auth.USER_IDS,'rooms':rooms,'families':sorted(auth.FAMILIES)}),encoding='utf-8')
    def heartbeats():
        while not heartbeat_stop.wait(2):
            for ws in list(sockets):
                try:ws.send_frame(b'\n')
                except OSError:pass
    heartbeat_thread=threading.Thread(target=heartbeats,daemon=True);heartbeat_thread.start()
    try:
        seed=auth.Client();address=auth.email('load-seed');student=auth.signup(seed,address);remember()
        # Only generated fixtures are seeded directly. All measured requests authenticate normally.
        actors=[(student['id'],address,'STUDENT')]
        for i in range(49):
            uid=str(uuid.uuid4());email=auth.email('load-'+str(i));role='TEACHER' if i%2==0 else 'STUDENT'
            env.sql("INSERT INTO identity.users(id,normalized_email,password_hash,name,role) SELECT '"+uid+"','"+email+"',password_hash,'가상 부하 회원','"+role+"' FROM identity.users WHERE id='"+student['id']+"'")
            auth.USER_IDS.append(uid);actors.append((uid,email,role));remember()
        for uid,email,role in actors:
            c=auth.Client();c.login(email);clients.append(c);remember()
        students=[i for i,a in enumerate(actors) if a[2]=='STUDENT'];teachers=[i for i,a in enumerate(actors) if a[2]=='TEACHER']
        room_for={}
        for si,ti in zip(students,teachers):
            inv=clients[ti].call('POST','/relationships/invitations',{'recipientId':actors[si][0]},201)[1]
            rel=clients[si].call('POST','/relationships/invitations/'+inv['id']+'/accept')[1]
            room=clients[si].call('POST','/chat/rooms',{'relationId':rel['id']},201)[1]['id'];rooms.append(room);room_for[si]=room;room_for[ti]=room;remember()
        assert len(room_for)==50
        print('LOAD setup: 50 authenticated synthetic users and25 owned rooms',flush=True)
        for c in clients:
            ws=chat.Stomp(c.access);assert ws.subscribe().startswith('RECEIPT');sockets.append(ws)
            c.csrf=c.call('GET','/auth/csrf')[1]['token']
        print('LOAD setup: 50 subscribed WebSockets with2-second client heartbeat',flush=True)
        if args.diagnostics:
            def diagnose():
                time.sleep(4)
                env.command('exec','-T','backend','sh','-c','kill -QUIT 1')
            diagnostic=threading.Thread(target=diagnose,daemon=True);diagnostic.start()
        barrier=threading.Barrier(50);start=time.monotonic();sent_at={}
        def actor(i):
            c=clients[i];rid=room_for[i];latencies=[];reads=[];sent=[]
            barrier.wait(timeout=30)
            for n in range(5):
                body=chat.payload('synthetic-load-'+str(n));begin=time.monotonic();sent_at[body['clientMessageId']]=begin
                response,msg=chat.raw_post(c,'/chat/rooms/'+rid+'/messages',body,threading.Barrier(1));latencies.append(time.monotonic()-begin)
                assert response==200;sent.append(msg['id'])
                begin=time.monotonic();c.call('GET','/chat/rooms/'+rid+'/messages?limit=30');reads.append(time.monotonic()-begin)
            return latencies,reads,sent
        # At-least-once delivery: allow transport duplicates; durable IDs remain unique.
        def receive(i):
            seen=set();dups=0;latency=[]
            while len(seen)<10:
                frame=sockets[i].receive(lambda f:f.startswith('MESSAGE'),timeout=60)
                event=json.loads(frame.split('\n\n',1)[1]);mid=event.get('payload',{}).get('id')
                if event.get('type')=='CHAT_MESSAGE':
                    assert event['resourceId']==room_for[i]
                    if mid in seen:dups+=1
                    else:latency.append(time.monotonic()-sent_at[event['payload']['clientMessageId']])
                    seen.add(mid)
            return seen,dups,latency
        with concurrent.futures.ThreadPoolExecutor(max_workers=100) as pool:
            readers=[pool.submit(receive,i) for i in range(50)]
            results=list(pool.map(actor,range(50)));received=[f.result() for f in readers]
        elapsed=time.monotonic()-start;ids=[mid for r in results for mid in r[2]];assert len(set(ids))==250
        for i,(seen,_,_) in enumerate(received):assert seen=={mid for k,r in enumerate(results) if room_for[k]==room_for[i] for mid in r[2]}
        duplicates=sum(r[1] for r in received)
        for rid in rooms:assert env.sql("SELECT count(*)::text||':'||count(DISTINCT client_message_id)::text FROM chat.chat_messages WHERE room_id='"+rid+"'")=='10:10'
        room_ids="'"+"','".join(rooms)+"'"
        stages=json.loads(env.sql("SELECT json_build_object('events',count(*),'published_samples',count(e.published_at),'create_to_consume_start_p95_ms',percentile_cont(.95) WITHIN GROUP(ORDER BY extract(epoch FROM(p.processed_at-e.created_at))*1000),'create_to_publish_p95_ms',percentile_cont(.95) WITHIN GROUP(ORDER BY extract(epoch FROM(e.published_at-e.created_at))*1000),'publish_to_consume_start_p95_ms',percentile_cont(.95) WITHIN GROUP(ORDER BY extract(epoch FROM(p.processed_at-e.published_at))*1000)) FROM common.outbox_events e JOIN common.processed_events p ON p.event_id=e.id AND p.consumer='chat-v1' WHERE e.room_id IN ("+room_ids+")"))
        report={'actors':50,'websockets':50,'rooms':25,'messages':250,'reads':250,'duration_s':round(elapsed,3),'write':stats([x for r in results for x in r[0]]),'read':stats([x for r in results for x in r[1]]),'send_to_ws_receive':stats([x for r in received for x in r[2]]),'lost_messages':0,'durable_duplicates':0,'observed_transport_duplicates':duplicates,'scope':'local CPU synthetic REST/WS; latency includes client scheduling, CSRF already acquired; duplicates observed until10 unique/receiver; no LLM load or production SLA','resources':env.command('ps','--format','json')}
        report['outbox_stages']=stages
        report['monotonic_resolution_ms']=time.get_clock_info('monotonic').resolution*1000
        if args.diagnostics:
            diagnostic.join(timeout=15)
            logs=env.command('logs','--no-color','--since','5m','backend')
            stacks=[line for line in logs.splitlines() if re.search(r'(?:\bat [a-zA-Z][\w.$]+\(|java.lang.Thread.State:|" #\d+|waiting to lock|parking to wait)',line)]
            (OUT/(args.label+'-threads.txt')).write_text('\n'.join(stacks),encoding='utf-8')
        (OUT/(args.label+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS 50-user message integrity; measured latency is not an SLA: '+json.dumps({k:v for k,v in report.items() if k!='resources'}),flush=True)
    finally:
        heartbeat_stop.set();heartbeat_thread.join(timeout=10)
        for ws in sockets:ws.close()
        if rooms:
            r="'"+"','".join(rooms)+"'";env.sql('BEGIN; SELECT id FROM common.outbox_events WHERE room_id IN ('+r+') FOR UPDATE; DELETE FROM common.notifications WHERE room_id IN ('+r+'); DELETE FROM common.processed_events WHERE event_id IN (SELECT id FROM common.outbox_events WHERE room_id IN ('+r+')); DELETE FROM common.outbox_events WHERE room_id IN ('+r+'); DELETE FROM chat.chat_messages WHERE room_id IN ('+r+'); DELETE FROM chat.chat_members WHERE room_id IN ('+r+'); DELETE FROM chat.chat_rooms WHERE id IN ('+r+'); COMMIT')
        if auth.USER_IDS:
            ids="'"+"','".join(auth.USER_IDS)+"'";env.sql('DELETE FROM identity.teacher_student_relations WHERE teacher_id IN ('+ids+') OR student_id IN ('+ids+'); DELETE FROM identity.relationship_invitations WHERE sender_id IN ('+ids+') OR recipient_id IN ('+ids+'); DELETE FROM identity.users WHERE id IN ('+ids+')')
            for uid in auth.USER_IDS:env.redis('redis','DEL','tutor:presence:'+uid)
        for family in auth.FAMILIES:env.redis('redis','DEL','tutor:auth:family:'+family)
        manifest.unlink(missing_ok=True);print('PASS load cleanup: owned fixture IDs/families removed',flush=True)


if __name__=='__main__':main()
