import { useEffect, useRef, useState } from 'react';
import { Client } from '@stomp/stompjs';
import { accessToken, api, refresh } from './api';
import type { Profile } from './api';

type Page<T> = { items: T[]; nextCursor: string | null; hasMore: boolean };
type Message = { id: string; roomId: string; roomSeq: number; senderId: string; clientMessageId: string; body: string; replyToId: string | null; createdAt: string };
type Room = { id: string; relationId: string; teacherId: string; studentId: string; partnerName: string; lastSeq: number; lastReadSeq: number; peerReadSeq: number; unreadCount: number; lastMessage: Message | null };
type Relation = { id: string; teacherId: string; studentId: string };
type History = Page<Message> & { beforeCursor: string | null; afterCursor: string };
type Pending = { clientMessageId: string; body: string; replyToId: string | null; state: 'sending' | 'failed' };
type Notification = { id: string; roomId: string; messageId: string; readAt: string | null };
export function ChatPanel({ user,visible=true }: { user: Profile;visible?:boolean }) {
  const visibleRef=useRef(visible);visibleRef.current=visible;
  const [rooms, setRooms] = useState<Room[]>([]);
  const [relations, setRelations] = useState<Relation[]>([]);
  const [selected, setSelected] = useState<Room | null>(null);
  const selectedRef = useRef<Room | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [pending, setPending] = useState<Pending[]>([]);
  const [draft, setDraft] = useState('');
  const [reply, setReply] = useState<Message | null>(null);
  const [before, setBefore] = useState<string | null>(null);
  const [after, setAfter] = useState<string | null>(null);
  const afterRef = useRef<string | null>(null);
  const [hasOlder, setHasOlder] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState('');
  const [online, setOnline] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  const bottom = useRef<HTMLDivElement>(null);
  function merge(rows: Message[]) {
    setMessages((old) => [...new Map([...old, ...rows].map((m) => [m.id, m])).values()].sort((a, b) => a.roomSeq - b.roomSeq));
    const keys = new Set(rows.map((m) => m.clientMessageId)); setPending((old) => old.filter((p) => !keys.has(p.clientMessageId)));
  }
  async function lists() {
    const [r, t, n] = await Promise.all([api<Page<Room>>('/chat/rooms?limit=100'), api<Page<Relation>>('/relationships?limit=100'), api<Page<Notification>>('/notifications?limit=100')]);
    setRooms(r.items); setRelations(t.items); setNotifications(n.items);
    const active = selectedRef.current;
    if (active) {
      const next = r.items.find((room) => room.id === active.id);
      if (!next) { generation.current++; selectedRef.current = null; setSelected(null); setMessages([]); setPending([]); }
      else { selectedRef.current = next; setSelected(next); }
    }
  }
  async function read(room: string, seq: number) { if (seq > 0 && visibleRef.current && document.visibilityState === 'visible') await api('/chat/rooms/' + room + '/read', 'PATCH', { lastReadSeq: seq }); }
  async function open(room: Room) {
    if(selectedRef.current?.id!==room.id)setDraft('');
    const version = ++generation.current; selectedRef.current = room; afterRef.current = null; setSelected(room); setMessages([]); setPending([]); setReply(null); setError('');
    try {
      const page = await api<History>('/chat/rooms/' + room.id + '/messages');
      if (generation.current !== version) return;
      merge(page.items); setBefore(page.beforeCursor); setAfter(page.afterCursor); afterRef.current = page.afterCursor; setHasOlder(page.hasMore);
      await read(room.id, page.items.at(-1)?.roomSeq ?? 0); await lists();
      const partner = user.id === room.teacherId ? room.studentId : room.teacherId;
      const status = await api<{ userId: string; online: boolean }[]>('/presence?userIds=' + partner);
      if (generation.current === version) setOnline(status[0]?.online ?? false);
    } catch (e) { if (generation.current === version) setError(e instanceof Error ? e.message : '대화를 불러올 수 없습니다.'); }
  }
  async function recover() {
    await lists(); const active = selectedRef.current;
    if (!active) { setError(''); return; }
    if (!afterRef.current) { await open(active); return; }
    const version = generation.current;
    let cursor: string | null = afterRef.current;
    while (cursor) {
      const page: History = await api<History>('/chat/rooms/' + active.id + '/messages?limit=100&afterCursor=' + encodeURIComponent(cursor));
      if (version !== generation.current || selectedRef.current?.id !== active.id) return;
      merge(page.items); setAfter(page.afterCursor); afterRef.current = page.afterCursor;
      await read(active.id, page.items.at(-1)?.roomSeq ?? 0);
      cursor = page.hasMore ? page.nextCursor : null;
    }
    await lists(); setError('');
  }
  useEffect(() => {
    let disposed = false;
    const client = new Client({ brokerURL: location.origin.replace(/^http/, 'ws') + '/ws', reconnectDelay: 2000, heartbeatIncoming: 10000, heartbeatOutgoing: 10000 });
    client.beforeConnect = async () => {
      while (!disposed) {
        try {
          const profile = await refresh();
          if (!profile || disposed) { void client.deactivate(); return; }
          client.connectHeaders = { Authorization: 'Bearer ' + accessToken() }; return;
        } catch {
          if (!disposed) setError('실시간 연결을 갱신하고 있습니다. 잠시만 기다려 주세요.');
          await new Promise<void>((resolve) => window.setTimeout(resolve, 2000));
        }
      }
      void client.deactivate();
    };
    client.onConnect = () => {
      if (disposed) return; setError('');
      const ready = crypto.randomUUID();
      client.watchForReceipt(ready, () => { if (disposed) return; setConnected(true); window.dispatchEvent(new Event('tutor-ai-reconnect')); void recover().catch((e: unknown) => setError(e instanceof Error ? e.message : '대화를 불러올 수 없습니다.')); });
      client.subscribe('/user/queue/events', (frame) => {
        try {
          const event: { type: string; resourceId: string; payload: Message } = JSON.parse(frame.body);
          if (event.type.startsWith('AI_')) { window.dispatchEvent(new CustomEvent('tutor-ai-event', { detail: event })); return; }
          const active = selectedRef.current;
          if (event.type === 'CHAT_MESSAGE' && active?.id === event.resourceId) { merge([event.payload]); void read(active.id, event.payload.roomSeq).catch(() => {}); }
          void lists().catch(() => {});
        } catch { setError('대화 동기화를 다시 시도해 주세요.'); }
      }, { receipt: ready });
      client.subscribe('/user/queue/errors', () => setError('요청을 처리하지 못했습니다. 대화를 새로고침해 주세요.'));
    };
    client.onWebSocketClose = () => { if (!disposed) setConnected(false); };
    client.onStompError = () => { if (!disposed) setError('실시간 연결을 갱신하고 있습니다.'); };
    client.activate(); void lists().catch((e: unknown) => setError(e instanceof Error ? e.message : '대화를 불러올 수 없습니다.'));
    const onVisible = () => { if (visibleRef.current && document.visibilityState === 'visible') void recover().catch(() => {}); };
    document.addEventListener('visibilitychange', onVisible);window.addEventListener('online',onVisible);
    return () => { disposed = true; generation.current++; void client.deactivate(); document.removeEventListener('visibilitychange', onVisible);window.removeEventListener('online',onVisible); };
  }, [user.id]);
  useEffect(() => { if(visible)bottom.current?.scrollIntoView({ block: 'nearest' }); }, [messages.length, pending.length,visible]);
  useEffect(()=>{if(visible)void recover().catch(()=>setError('대화 동기화를 다시 시도해 주세요.'));},[visible]);
  useEffect(() => {
    if (!selected) return;
    const id = selected.id;
    const partner = user.id === selected.teacherId ? selected.studentId : selected.teacherId;
    const timer = window.setInterval(() => { if (document.visibilityState !== 'visible') return; void api<{ online: boolean }[]>('/presence?userIds=' + partner).then((status) => { if (selectedRef.current?.id === id) setOnline(status[0]?.online ?? false); }).catch(() => setOnline(false)); }, 20000);
    return () => window.clearInterval(timer);
  }, [selected?.id, user.id]);
  async function send(item: Pending, roomId: string) {
    setPending((old) => [...old.filter((p) => p.clientMessageId !== item.clientMessageId), { ...item, state: 'sending' }]); setError('');
    try { const final = await api<Message>('/chat/rooms/' + roomId + '/messages', 'POST', { clientMessageId: item.clientMessageId, body: item.body, replyToId: item.replyToId }); if (selectedRef.current?.id === roomId) merge([final]); await lists(); }
    catch (e) { if (selectedRef.current?.id === roomId) { setPending((old) => old.map((p) => p.clientMessageId === item.clientMessageId ? { ...p, state: 'failed' } : p)); setError(e instanceof Error ? e.message : '메시지를 보내지 못했습니다.'); } }
  }
  return <section className="chat-workspace" aria-label="일반 채팅">
    <div className="chat-title"><div><p className="eyebrow">선생님과 학생의 대화</p><h2>일반 채팅</h2></div><span className={'connection ' + (connected ? 'live' : '')}>{connected ? '실시간 연결됨' : '연결 확인 중 · 저장된 대화 이용 가능'}</span><button onClick={() => void recover().catch((e: unknown) => setError(e instanceof Error ? e.message : '동기화 오류'))}>대화 새로고침</button></div>
    <div className="chat-grid"><nav className="room-list" aria-label="채팅방 목록">
      {!rooms.length && <p className="muted">담당 관계를 연결한 뒤 대화를 시작하세요.</p>}
      {rooms.map((room) => <button className={selected?.id === room.id ? 'room active' : 'room'} key={room.id} onClick={() => void open(room)}><strong>{room.partnerName}</strong><span>{room.lastMessage?.body.slice(0, 45) ?? '대화를 시작해 보세요.'}</span>{room.unreadCount > 0 && <b className="unread">{room.unreadCount}</b>}</button>)}
      {relations.filter((r) => !rooms.some((room) => room.relationId === r.id)).map((r) => <button key={r.id} disabled={busy} onClick={() => { setBusy(true); void api<Room>('/chat/rooms', 'POST', { relationId: r.id }).then(async (room) => { await lists(); await open(room); }).catch((e: unknown) => setError(e instanceof Error ? e.message : '방 생성 오류')).finally(() => setBusy(false)); }}>연결된 {user.role === 'STUDENT' ? '선생님' : '학생'}과 대화 시작</button>)}
      <h3>알림</h3>{!notifications.some((n) => !n.readAt) && <p className="muted">새 알림이 없습니다.</p>}{notifications.filter((n) => !n.readAt).map((n) => <button className="notification" key={n.id} onClick={() => void api('/notifications/' + n.id + '/read', 'PATCH').then(async () => { const room = rooms.find((r) => r.id === n.roomId); if (room) await open(room); await lists(); }).catch((e: unknown) => setError(e instanceof Error ? e.message : '알림 오류'))}>새 메시지 확인</button>)}
    </nav><div className="conversation">
      {selected ? <><div className="conversation-heading"><strong>{selected.partnerName}</strong><span className="muted">{online ? '접속 중' : '현재 오프라인'}</span></div><div className="message-list" aria-label="메시지 목록">
        {hasOlder && before && <button onClick={() => { const room = selected.id; const version = generation.current; void api<History>('/chat/rooms/' + room + '/messages?beforeCursor=' + encodeURIComponent(before)).then((page) => { if (version !== generation.current) return; merge(page.items); setBefore(page.beforeCursor); setHasOlder(page.hasMore); }).catch((e: unknown) => setError(e instanceof Error ? e.message : '이전 대화 오류')); }}>이전 대화 보기</button>}
        {!messages.length && <p className="empty-state">첫 질문이나 인사를 보내 보세요.</p>}
        {messages.map((m) => <article key={m.id} className={'message ' + (m.senderId === user.id ? 'mine' : '')}>{m.replyToId && <blockquote>{messages.find((p) => p.id === m.replyToId)?.body.slice(0, 80) ?? '이전 메시지에 대한 답변'}</blockquote>}<p>{m.body}</p><div className="message-meta"><time>{new Date(m.createdAt).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}</time>{m.senderId === user.id && <span>{m.roomSeq <= selected.peerReadSeq ? '읽음' : '저장됨'}</span>}<button className="text-button" onClick={() => setReply(m)}>답변</button></div></article>)}
        {pending.map((p) => <article className="message mine pending" key={p.clientMessageId}><p>{p.body}</p><small>{p.state === 'sending' ? '전송 중…' : '전송 결과를 확인하지 못했습니다.'}</small>{p.state === 'failed' && <button onClick={() => void send(p, selected.id)}>같은 메시지 재시도</button>}</article>)}<div ref={bottom} />
      </div>{reply && <div className="reply-preview"><span>답변할 메시지: {reply.body.slice(0, 80)}</span><button className="text-button" onClick={() => setReply(null)}>취소</button></div>}
      <form className="composer" onSubmit={(e) => { e.preventDefault(); const body = draft.trim(); if (!body) return; if (new TextEncoder().encode(body).length > 8000) { setError('메시지는 UTF-8 8,000바이트 이하여야 합니다.'); return; } const item: Pending = { clientMessageId: crypto.randomUUID(), body, replyToId: reply?.id ?? null, state: 'sending' }; setDraft(''); setReply(null); void send(item, selected.id); }}><label className="sr-only" htmlFor="chat-body">메시지</label><textarea id="chat-body" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={8000} placeholder="질문이나 메시지를 입력하세요." rows={3} /><button disabled={!draft.trim()}>메시지 보내기</button></form>
      </> : <p className="empty-state">채팅방을 선택하면 대화를 볼 수 있습니다.</p>}
    </div></div>{error && <p role="alert" className="feedback error">{error}</p>}<span className="sr-only">{after ? '대화 동기화됨' : ''}</span>
  </section>;
}
