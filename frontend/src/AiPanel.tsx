import { useEffect, useRef, useState } from 'react';
import { api } from './api';
type Session = { id: string; threadId: string; title: string; status: 'OPEN' | 'CLOSED' };
type Message = { id: string; messageSeq: number; role: string; body: string; clientMessageId: string; turnStatus: string };
type Page<T> = { items: T[]; nextCursor: string | null; hasMore: boolean };
type Pending = { clientMessageId: string; body: string };
export function AiPanel() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [sessionCursor, setSessionCursor] = useState<string | null>(null);
  const [active, setActive] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const generation = useRef(0);
  const alive = useRef(true);
  async function list() { const p = await api<Page<Session>>('/ai/sessions'); if (alive.current) { setSessions(p.items); setSessionCursor(p.nextCursor); } }
  async function open(s: Session) {
    const version = ++generation.current; setActive(s); setMessages([]); setPending(null); setError('');
    try { const p = await api<Page<Message>>('/ai/sessions/' + s.id + '/messages'); if (alive.current && version === generation.current) { setMessages(p.items); setCursor(p.nextCursor); } }
    catch { if (alive.current && version === generation.current) setError('상담 이력을 불러오지 못했습니다.'); }
  }
  useEffect(() => { alive.current = true; void list().catch(() => setError('상담 목록을 불러오지 못했습니다.')); return () => { alive.current = false; generation.current++; }; }, []);
  async function send(item: Pending) {
    if (!active) return; const id = active.id; const version = generation.current;
    setBusy(true); setPending(item); setError('');
    try {
      const turn = await api<{ messages: Message[] }>('/ai/sessions/' + id + '/turns', 'POST', item);
      if (alive.current && version === generation.current) { setMessages(old => [...new Map([...old, ...turn.messages].map(m => [m.id, m])).values()].sort((a, b) => a.messageSeq - b.messageSeq)); setPending(null); }
    } catch { if (alive.current && version === generation.current) setError('답변을 확인하지 못했습니다. 이력을 확인하거나 같은 질문으로 재시도해 주세요.'); }
    finally { if (alive.current) setBusy(false); }
  }
  return <section className="chat-workspace ai-workspace" aria-label="AI 학습 상담"><div className="chat-title"><div><p className="eyebrow">스스로 이해하는 배움</p><h2>AI 학습 상담</h2></div><button disabled={busy} onClick={() => { setBusy(true); void api<Session>('/ai/sessions', 'POST', {}).then(async s => { await list(); await open(s); }).catch(() => setError('새 상담을 만들지 못했습니다.')).finally(() => setBusy(false)); }}>새 상담 시작</button></div>
    <p className="muted">AI 답변은 틀릴 수 있어요. 풀이 과정을 확인하고 개인정보는 입력하지 마세요.</p>
    <div className="chat-grid"><nav className="room-list" aria-label="AI 상담 목록">{!sessions.length && <p className="muted">새 상담에서 학습 질문을 시작하세요.</p>}{sessions.map(s => <button className={active?.id === s.id ? 'room active' : 'room'} disabled={busy} key={s.id} onClick={() => void open(s)}><strong>{s.title}</strong><span>{s.status === 'CLOSED' ? '종료된 상담' : '이어갈 수 있는 상담'}</span></button>)}{sessionCursor && <button disabled={busy} onClick={() => void api<Page<Session>>('/ai/sessions?cursor=' + encodeURIComponent(sessionCursor)).then(p => { setSessions(old => [...old, ...p.items]); setSessionCursor(p.nextCursor); }).catch(() => setError('목록을 불러오지 못했습니다.'))}>상담 더 보기</button>}</nav>
    <div className="conversation">{active ? <><div className="conversation-heading"><strong>{active.title}</strong><div><button className="text-button" disabled={busy} onClick={() => void open(active)}>상담 이력 새로고침</button>{active.status === 'OPEN' && <button className="text-button" disabled={busy} onClick={() => void api<Session>('/ai/sessions/' + active.id + '/close', 'POST').then(s => { setActive(s); void list(); }).catch(() => setError('상담을 종료하지 못했습니다.'))}>상담 종료</button>}</div></div>
    <div className="message-list" aria-label="AI 메시지 목록">{messages.map(m => <article className={'message ' + (m.role === 'USER' ? 'mine' : '')} key={m.id}><small>{m.role === 'USER' ? '나의 질문' : 'AI 튜터'}</small><p>{m.body}</p>{m.role === 'USER' && m.turnStatus !== 'SUCCEEDED' && <small>{m.turnStatus === 'RUNNING' ? '답변 확인 중' : '답변 생성 실패'}</small>}</article>)}{cursor && <button disabled={busy} onClick={() => void api<Page<Message>>('/ai/sessions/' + active.id + '/messages?cursor=' + encodeURIComponent(cursor)).then(p => { setMessages(old => [...new Map([...old, ...p.items].map(m => [m.id, m])).values()].sort((a,b) => a.messageSeq-b.messageSeq)); setCursor(p.nextCursor); }).catch(() => setError('이력을 불러오지 못했습니다.'))}>다음 대화 보기</button>}{busy && pending && <p role="status" className="muted">질문을 차근차근 살펴보고 있어요…</p>}</div>
    {active.status === 'OPEN' ? <><form className="composer" onSubmit={e => { e.preventDefault(); const body = draft.trim(); if (!body) return; if (new TextEncoder().encode(body).length > 2000) { setError('질문은 UTF-8 2,000바이트 이하여야 합니다.'); return; } setDraft(''); void send({ clientMessageId: crypto.randomUUID(), body }); }}><label className="sr-only" htmlFor="ai-question">학습 질문</label><textarea id="ai-question" rows={3} value={draft} onChange={e => setDraft(e.target.value)} maxLength={2000} disabled={busy || Boolean(pending)} placeholder="어떤 부분이 어려운지 알려주세요." /><button disabled={busy || Boolean(pending) || !draft.trim()}>AI에게 질문하기</button></form>{pending && !busy && <div className="reply-preview"><span>{pending.body}</span><button onClick={() => void send(pending)}>같은 질문 재시도</button></div>}</> : <p className="muted">종료된 상담입니다. 새 상담을 시작할 수 있어요.</p>}</> : <p className="empty-state">상담을 선택하거나 새로 시작하세요.</p>}</div></div>{error && <p role="alert" className="feedback error">{error}</p>}
  </section>;
}
