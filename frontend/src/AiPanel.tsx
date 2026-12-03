import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import {MemoryPanel} from './MemoryPanel';
import {DocumentPanel,AnswerSources} from './DocumentPanel';
type Session = { id: string; title: string; status: string };
type Message = { id: string; turnId:string; messageSeq: number; role: string; body: string; turnStatus: string };
type Job = { jobId: string; sessionId: string; seq: number; status: string; attempt: number; fence: number; generation: number; errorCode: string | null };
type Page<T> = { items: T[]; nextCursor: string | null; hasMore: boolean };
type Pending = { clientMessageId: string; body: string };
type Preview = { jobId: string; attempt: number; fence: number; generation: number; seq: number; delta: string };
const terminal = (j: Job) => ['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(j.status);
const label: Record<string,string> = { QUEUED: '대기 중', RUNNING: '답변 생성 중', RETRY_WAIT: '다시 연결 중', SUCCEEDED: '답변 저장됨', FAILED: '답변 생성 실패', CANCELLED: '취소됨' };
export function AiPanel({onManageMemory,onManageDocuments}:{onManageMemory?:()=>void;onManageDocuments?:()=>void}={}) {
  const [sessions,setSessions]=useState<Session[]>([]),[sessionCursor,setSessionCursor]=useState<string|null>(null);
  const [active,setActive]=useState<Session|null>(null),[messages,setMessages]=useState<Message[]>([]),[jobs,setJobs]=useState<Job[]>([]);
  const [syncError,setSyncError]=useState('');
  const [previews,setPreviews]=useState<Record<string,Preview>>({});
  const [draft,setDraft]=useState(''),[pending,setPending]=useState<Pending|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [deleteOpen,setDeleteOpen]=useState(false),[memoryOpen,setMemoryOpen]=useState(false),[documentsOpen,setDocumentsOpen]=useState(false);
  const generation=useRef(0),alive=useRef(true),selected=useRef<Session|null>(null),known=useRef<Job[]>([]),syncing=useRef(false);
  function updateJobs(rows: Job[]) { const ordered=[...rows].sort((a,b)=>a.seq-b.seq);known.current=ordered;setJobs(ordered);setPreviews(old=>Object.fromEntries(Object.entries(old).filter(([id,p])=>ordered.some(j=>j.jobId===id&&j.status==='RUNNING'&&j.attempt===p.attempt&&j.fence===p.fence&&j.generation===p.generation)))); }
  async function list() { const p=await api<Page<Session>>('/ai/sessions');if(alive.current){setSessions(p.items);setSessionCursor(p.nextCursor);} }
  async function sync() {
    const s=selected.current;if(!s||syncing.current)return;const version=generation.current;syncing.current=true;
    try {
      const rows=await api<Job[]>('/ai/sessions/'+s.id+'/jobs');
      let cursor:string|null=null;const all:Message[]=[];
      do { const p:Page<Message>=await api<Page<Message>>('/ai/sessions/'+s.id+'/messages?limit=100'+(cursor?'&cursor='+encodeURIComponent(cursor):''));all.push(...p.items);cursor=p.nextCursor; } while(cursor&&alive.current&&version===generation.current);
      if(alive.current&&version===generation.current){updateJobs(rows);setMessages(all);setSyncError('');}
    } catch (e) { if(e instanceof ApiError&&e.status===404&&version===generation.current){generation.current++;selected.current=null;setActive(null);setMessages([]);updateJobs([]);setPreviews({});void list();}else{if(alive.current&&version===generation.current)setSyncError('상담 상태를 갱신하지 못했습니다. 연결 후 새로고침해 주세요.');throw e;} } finally { syncing.current=false; }
  }
  async function open(s:Session) { if(selected.current?.id!==s.id)setDraft('');generation.current++;selected.current=s;setActive(s);setMessages([]);updateJobs([]);setPreviews({});setPending(null);setDeleteOpen(false);setError('');try{await sync();}catch{setError('상담 이력을 불러오지 못했습니다.');} }
  useEffect(()=>{
    alive.current=true;void list().catch(()=>setError('상담 목록을 불러오지 못했습니다.'));
    const receive=(raw:Event)=>{
      const e=(raw as CustomEvent<{type:string;resourceId:string;payload:Preview|Job}>).detail;
      if(e.resourceId!==selected.current?.id)return;
      if(e.type==='AI_FINAL') { const job=e.payload as Job;updateJobs([...known.current.filter(j=>j.jobId!==job.jobId),job].sort((a,b)=>a.seq-b.seq));void sync().catch(()=>{}); }
      if(e.type==='AI_PREVIEW') { const p=e.payload as Preview;const j=known.current.find(j=>j.jobId===p.jobId);if(!j||j.status!=='RUNNING'||j.attempt!==p.attempt||j.fence!==p.fence||j.generation!==p.generation){void sync().catch(()=>{});return;}
        setPreviews(old=>{const previous=old[p.jobId];if(previous&&(previous.attempt>p.attempt||(previous.attempt===p.attempt&&previous.seq>=p.seq)))return old;const text=previous?.attempt===p.attempt?previous.delta:'';if(new TextEncoder().encode(text+p.delta).length>8000)return old;return {...old,[p.jobId]:{...p,delta:text+p.delta}};});
      }
    };
    const reconnect=()=>{setPreviews({});void sync().catch(()=>{});};
    const openSource=(raw:Event)=>{const id=(raw as CustomEvent<string>).detail;if(typeof id!=='string'||!/^[a-f0-9-]{36}$/i.test(id))return;const version=generation.current;void api<Session>('/ai/sessions/'+id).then(s=>{if(alive.current&&version===generation.current)void open(s);}).catch(()=>setError('현재 확인할 수 있는 상담 근거가 없습니다.'));};
    window.addEventListener('tutor-ai-open',openSource);
    const offline=()=>setSyncError('인터넷 연결이 끊겼습니다. 진행 중 답변은 연결 후 확인해 주세요.');
    window.addEventListener('offline',offline);
    window.addEventListener('tutor-ai-event',receive);window.addEventListener('tutor-ai-reconnect',reconnect);
    const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void sync().catch(()=>{});},2000);
    return()=>{alive.current=false;generation.current++;window.clearInterval(timer);window.removeEventListener('tutor-ai-open',openSource);window.removeEventListener('offline',offline);window.removeEventListener('tutor-ai-event',receive);window.removeEventListener('tutor-ai-reconnect',reconnect);};
  },[]);
  async function send(item:Pending) {const s=selected.current;if(!s)return;const version=generation.current;setBusy(true);setPending(item);setError('');
    try {await api('/ai/sessions/'+s.id+'/messages','POST',item);if(alive.current&&version===generation.current){setPending(null);await sync();}}
    catch {if(alive.current&&version===generation.current)setError('질문 등록을 확인하지 못했습니다. 같은 질문으로 재시도해 주세요.');}
    finally{if(alive.current)setBusy(false);}
  }
  async function remove() {const s=selected.current;if(!s)return;setBusy(true);try{await api('/ai/sessions/'+s.id,'DELETE');generation.current++;selected.current=null;setActive(null);setMessages([]);updateJobs([]);setPreviews({});setPending(null);await list();}catch{setError('상담을 삭제하지 못했습니다.');}finally{setBusy(false);} }
  return <section className="chat-workspace ai-workspace" aria-label="AI 학습 상담"><div className="chat-title"><div><p className="eyebrow">스스로 이해하는 배움</p><h2>AI 학습 상담</h2></div><button disabled={busy} onClick={()=>{setBusy(true);void api<Session>('/ai/sessions','POST',{}).then(async s=>{await list();await open(s);}).catch(()=>setError('새 상담을 만들지 못했습니다.')).finally(()=>setBusy(false));}}>새 상담 시작</button></div>
    {syncError&&<p className="feedback" role="status">{syncError}</p>}
    <p className="muted">AI 답변은 틀릴 수 있어요. 풀이 과정을 확인하고 개인정보는 입력하지 마세요.</p>
    <button className="text-button" aria-expanded={memoryOpen} onClick={()=>onManageMemory?onManageMemory():setMemoryOpen(!memoryOpen)}>나의 학습 기억 {memoryOpen?'닫기':'관리'}</button>{memoryOpen&&<MemoryPanel/>}
    <button className="text-button" aria-expanded={documentsOpen} onClick={()=>onManageDocuments?onManageDocuments():setDocumentsOpen(!documentsOpen)}>나의 학습 자료 {documentsOpen?'닫기':'관리'}</button>{documentsOpen&&<DocumentPanel/>}
    <div className="chat-grid"><nav className="room-list" aria-label="AI 상담 목록">{!sessions.length&&<p className="muted">새 상담에서 학습 질문을 시작하세요.</p>}{sessions.map(s=><button className={active?.id===s.id?'room active':'room'} disabled={busy} key={s.id} onClick={()=>void open(s)}><strong>{s.title}</strong><span>{s.status==='CLOSED'?'종료된 상담':'이어갈 수 있는 상담'}</span></button>)}{sessionCursor&&<button onClick={()=>void api<Page<Session>>('/ai/sessions?cursor='+encodeURIComponent(sessionCursor)).then(p=>{setSessions(old=>[...old,...p.items]);setSessionCursor(p.nextCursor);}).catch(()=>setError('목록을 불러오지 못했습니다.'))}>상담 더 보기</button>}</nav>
    <div className="conversation">{active?<><div className="conversation-heading"><strong>{active.title}</strong><div><button className="text-button" disabled={busy} onClick={()=>void sync().catch(()=>setError('이력을 불러오지 못했습니다.'))}>상담 이력 새로고침</button>{active.status==='OPEN'&&<button className="text-button" disabled={busy} onClick={()=>void api<Session>('/ai/sessions/'+active.id+'/close','POST').then(s=>{selected.current=s;setActive(s);void list();}).catch(()=>setError('상담을 종료하지 못했습니다.'))}>상담 종료</button>}<button className="text-button danger" disabled={busy} onClick={()=>setDeleteOpen(!deleteOpen)}>상담 삭제</button></div></div>
    {deleteOpen&&<div className="reply-preview"><span>이 상담의 대화 원본을 삭제합니다. 진행 중 답변도 저장하지 않습니다.</span><button className="danger-button" disabled={busy} onClick={()=>void remove()}>삭제 확인</button><button onClick={()=>setDeleteOpen(false)}>취소</button></div>}<div className="message-list" aria-label="AI 메시지 목록">{messages.map(m=><article className={'message '+(m.role==='USER'?'mine':'')} key={m.id}><small>{m.role==='USER'?'나의 질문':'AI 튜터'}</small><p>{m.body}</p>{m.role==='ASSISTANT'&&m.turnId&&<AnswerSources job={m.turnId}/>}{m.role==='USER'&&m.turnStatus!=='SUCCEEDED'&&<small>{label[m.turnStatus]??m.turnStatus}</small>}</article>)}{Object.values(previews).map(p=><article className="message pending" key={p.jobId}><small>AI 답변 미리보기 · 저장 전</small><p>{p.delta}</p></article>)}</div>
    <div className="ai-job-list" aria-label="AI 작업 상태" aria-live="polite">{jobs.slice(-20).map(j=><div key={j.jobId}><span>질문 {j.seq} · {label[j.status]??j.status}</span>{j.status==='FAILED'&&active.status==='OPEN'&&<button className="text-button" onClick={()=>{setDraft(messages.find(m=>m.turnId===j.jobId&&m.role==='USER')?.body??'');document.getElementById('ai-question')?.focus();}}>질문 {j.seq} 다시 쓰기</button>}{!terminal(j)&&<button className="text-button" onClick={()=>void api<Job>('/ai/jobs/'+j.jobId+'/cancel','POST').then(result=>{updateJobs(known.current.map(old=>old.jobId===result.jobId?result:old));void sync();}).catch(()=>setError('작업 상태를 다시 확인해 주세요.'))}>응답 취소</button>}</div>)}</div>
    {active.status==='OPEN'?<><form className="composer" onSubmit={e=>{e.preventDefault();const body=draft.trim();if(!body)return;if(new TextEncoder().encode(body).length>1600){setError('질문이 너무 깁니다. 나누어 입력해 주세요.');return;}setDraft('');void send({clientMessageId:crypto.randomUUID(),body});}}><label className="sr-only" htmlFor="ai-question">학습 질문</label><textarea id="ai-question" rows={3} value={draft} onChange={e=>setDraft(e.target.value)} maxLength={2000} disabled={busy||Boolean(pending)} placeholder="어떤 부분이 어려운지 알려주세요."/><button disabled={busy||Boolean(pending)||!draft.trim()}>AI에게 질문하기</button></form>{pending&&!busy&&<div className="reply-preview"><span>{pending.body}</span><button onClick={()=>void send(pending)}>같은 질문 재시도</button></div>}</>:<p className="muted">종료된 상담입니다. 진행 중 답변은 저장되며 새 상담을 시작할 수 있어요.</p>}</>:<p className="empty-state">상담을 선택하거나 새로 시작하세요.</p>}</div></div>{error&&<p role="alert" className="feedback error">{error}</p>}
  </section>;
}
