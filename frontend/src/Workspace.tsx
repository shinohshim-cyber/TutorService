import {useEffect,useRef,useState} from 'react';
import type {Profile} from './api';
export type View='chat'|'ai'|'memories'|'documents'|'learning'|'account';
const titles:Record<View,string>={chat:'일반 채팅',ai:'AI 상담',memories:'학습 기억',documents:'학습 자료',learning:'학습 돌아보기',account:'내 정보·담당 관계'};
const allowed=(role:Profile['role']):View[]=>role==='STUDENT'?['chat','ai','memories','documents','learning','account']:['chat','account'];
export function useWorkspace(user:Profile|null){
 const [view,setView]=useState<View>('chat');
 useEffect(()=>{const read=()=>{const next=location.hash.slice(1) as View;setView(user&&allowed(user.role).includes(next)?next:'chat');};read();window.addEventListener('hashchange',read);return()=>window.removeEventListener('hashchange',read);},[user?.id,user?.role]);
 const navigate=(next:View)=>{if(user&&allowed(user.role).includes(next)){setView(next);location.hash=next;}};
 return {view,navigate};
}
export function WorkspaceNav({user,view,onChange}:{user:Profile;view:View;onChange:(v:View)=>void}){
 const first=useRef(true);
 useEffect(()=>{if(first.current){first.current=false;return;}document.getElementById('workspace-heading')?.focus();},[view]);
 return <><nav className="workspace-nav" aria-label="학습 공간 메뉴">{allowed(user.role).map(v=><button key={v} aria-current={view===v?'page':undefined} onClick={()=>onChange(v)}>{titles[v]}</button>)}</nav><div className="workspace-heading"><p className="eyebrow">{user.role==='STUDENT'?'학생 학습 공간':'선생님 상담 공간'}</p><h1 id="workspace-heading" tabIndex={-1}>{titles[view]}</h1><p className="muted">{user.role==='STUDENT'?'선생님과의 대화와 나만의 AI 학습 기록을 구분해 살펴보세요.':'담당 학생과의 대화와 연결 관계를 관리하세요.'}</p></div></>;
}
export function ConnectionNotice(){
 const [online,setOnline]=useState(navigator.onLine);
 useEffect(()=>{const update=()=>{setOnline(navigator.onLine);if(navigator.onLine)window.dispatchEvent(new Event('tutor-ai-reconnect'));};window.addEventListener('online',update);window.addEventListener('offline',update);return()=>{window.removeEventListener('online',update);window.removeEventListener('offline',update);};},[]);
 return !online?<p className="feedback" role="status">인터넷 연결을 확인해 주세요. 저장 상태는 연결 복구 후 갱신됩니다. 진행 중인 AI 작업은 계속 처리될 수 있습니다.</p>:null;
}
