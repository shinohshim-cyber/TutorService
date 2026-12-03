import {useEffect,useState} from 'react';
import {api,ApiError} from './api';
type Memory={id:string;type:string;value:string;status:string;revision:number;manual:boolean;expiresAt:string;updatedAt:string;sources:{sessionId:string;createdAt:string}[]};
type Page={items:Memory[];nextCursor:string|null;hasMore:boolean};
const names:Record<string,string>={GOAL:'학습 목표',PREFERENCE:'설명 선호',WEAKNESS:'어려운 개념 · 나의 진술',PROGRESS:'학습 진도 · 나의 진술'};
export function MemoryPanel({onOpenSource}:{onOpenSource?:(id:string)=>void}={}){
 const [items,setItems]=useState<Memory[]>([]),[cursor,setCursor]=useState<string|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [edit,setEdit]=useState<Memory|null>(null),[draft,setDraft]=useState(''),[removing,setRemoving]=useState<Memory|null>(null);
 async function load(){const p=await api<Page>('/ai/memories');setItems(p.items);setCursor(p.nextCursor);}
 useEffect(()=>{let alive=true;void api<Page>('/ai/memories').then(p=>{if(alive){setItems(p.items);setCursor(p.nextCursor);}}).catch(()=>{if(alive)setError('기억을 불러오지 못했습니다.');});return()=>{alive=false;};},[]);
 async function mutate(action:()=>Promise<unknown>){setBusy(true);setError('');try{await action();setEdit(null);setRemoving(null);await load();}catch(e){if(e instanceof ApiError&&e.status===409){setError('기억이 변경되었습니다. 새로고침 후 다시 선택해 주세요.');await load();setEdit(null);setRemoving(null);}else setError('변경하지 못했습니다. 학습 내용만 짧게 입력하고 개인정보는 제외해 주세요.');}finally{setBusy(false);}}
 return <section className="memory-panel" aria-label="나의 학습 기억"><div className="memory-heading"><div><p className="eyebrow">내가 관리하는 배움</p><h3>나의 학습 기억</h3></div><button className="text-button" disabled={busy} onClick={()=>{setBusy(true);void load().catch(()=>setError('기억을 불러오지 못했습니다.')).finally(()=>setBusy(false));}}>기억 새로고침</button></div>
 <p className="muted">상담을 마치면 직접 말한 학습 목표와 선호가 정리됩니다. 다른 상담에서도 참고할 수 있고, 언제든 수정하거나 지울 수 있어요.</p>
 {!items.length&&<p className="empty-state">아직 저장된 학습 기억이 없습니다.</p>}
 <div className="memory-list">{items.map(m=><article className="memory-card" key={m.id}><div className="memory-meta"><strong>{names[m.type]??m.type}</strong><span>{m.status==='CONFLICT'?'확인 필요':m.manual?'직접 수정':'대화에서 정리'}</span></div><p>{m.value}</p>
 <small>보관 기한 {new Date(m.expiresAt).toLocaleDateString('ko-KR')} · 조회해도 기한이 늘어나지 않아요.</small>
 {m.status==='CONFLICT'&&<p className="memory-conflict">서로 다른 내용이 있어 답변에 사용하지 않습니다. 원하는 내용으로 수정해 주세요.</p>}
 <details><summary>{m.sources.length?`대화 근거 ${m.sources.length}건`:'내가 직접 수정한 내용'}</summary>{m.sources.map((s,i)=><p className="muted" key={i}>학습 상담 · {new Date(s.createdAt).toLocaleDateString('ko-KR')}{onOpenSource&&<button className="text-button" onClick={()=>onOpenSource(s.sessionId)}>상담 근거 열기</button>}</p>)}</details>
 <div className="memory-actions"><button className="text-button" disabled={busy} onClick={()=>{setEdit(m);setDraft(m.value);setRemoving(null);setError('');}}>기억 수정</button><button className="text-button danger" disabled={busy} onClick={()=>{setRemoving(m);setEdit(null);setError('');}}>기억 삭제</button></div>
 {edit?.id===m.id&&<form className="memory-edit" onSubmit={e=>{e.preventDefault();void mutate(()=>api('/ai/memories/'+m.id,'PATCH',{revision:edit.revision,value:draft.trim()}));}}><label htmlFor={'memory-'+m.id}>학습 기억 수정</label><textarea id={'memory-'+m.id} value={draft} onChange={e=>setDraft(e.target.value)} maxLength={120} rows={3} required disabled={busy}/><small>120자 이내의 학습 내용만 입력해 주세요. 수정하면 진행 중인 AI 답변이 취소될 수 있습니다.</small><div><button disabled={busy||!draft.trim()}>수정 저장</button><button type="button" className="text-button" disabled={busy} onClick={()=>setEdit(null)}>수정 취소</button></div></form>}
 {removing?.id===m.id&&<div className="memory-confirm"><p>이 기억을 지울까요? 이전 대화 원문은 유지되며 같은 내용이 자동으로 다시 저장되지 않게 처리합니다. 진행 중인 답변은 취소될 수 있습니다.</p><button className="danger-button" disabled={busy} onClick={()=>void mutate(()=>api('/ai/memories/'+m.id,'DELETE',{revision:removing.revision}))}>기억 삭제 확인</button><button className="text-button" disabled={busy} onClick={()=>setRemoving(null)}>삭제 취소</button></div>}</article>)}</div>
 {cursor&&<button disabled={busy} onClick={()=>{setBusy(true);void api<Page>('/ai/memories?cursor='+encodeURIComponent(cursor)).then(p=>{setItems(old=>[...old,...p.items]);setCursor(p.nextCursor);}).catch(()=>setError('기억을 불러오지 못했습니다.')).finally(()=>setBusy(false));}}>기억 더 보기</button>}
 {error&&<p role="alert" className="feedback error">{error}</p>}
 </section>;
}
