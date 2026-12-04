import {test,expect,type Page,type BrowserContext} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
const root=resolve('..'),file=resolve(root,'outputs/ui-verification/fixture.json');
const control=(action:string)=>JSON.parse(execFileSync('docker',['compose','--env-file',resolve(root,'.env'),'-f',resolve(root,'infra/compose.yml'),'exec','-T','ai-service','python','-c',`import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:11436/control/${action}',timeout=3).read().decode())`],{encoding:'utf8'}));
const nav=(p:Page)=>p.getByRole('navigation',{name:'학습 공간 메뉴',exact:true});
async function move(p:Page,name:string){await nav(p).getByRole('button',{name,exact:true}).click();await expect(p.locator('#workspace-heading')).toHaveText(name);}
async function login(p:Page,email:string,password:string){await p.goto('/');await p.getByLabel('이메일',{exact:true}).fill(email);await p.getByLabel('비밀번호',{exact:true}).fill(password);await p.getByRole('button',{name:'로그인',exact:true}).click();await nav(p).waitFor();}
async function accessibility(p:Page){const result=await new AxeBuilder({page:p}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();expect(result.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target)}))).toEqual([]);}

test('역할·메뉴·읽음·오프라인·AI 상태·개인 근거·접근성 통합 여정',async({browser})=>{
 test.setTimeout(300000);const data=JSON.parse(readFileSync(file,'utf8'));
 const contexts:BrowserContext[]=[];const sc=await browser.newContext({viewport:{width:1440,height:1100}}),tc=await browser.newContext(),oc=await browser.newContext();contexts.push(sc,tc,oc);
 let dropEvents=false;
 await sc.routeWebSocket('**/ws',ws=>{const server=ws.connectToServer();server.onMessage(message=>{if(!dropEvents)ws.send(message);});ws.onMessage(message=>server.send(message));});
 const s=await sc.newPage(),t=await tc.newPage(),o=await oc.newPage(),errors:string[]=[];
 for(const p of [s,t,o])p.on('pageerror',e=>errors.push(e.message));
 try{
  await login(s,data.studentEmail,data.password);await login(t,data.teacherEmail,data.password);await login(o,data.otherEmail,data.password);
  await expect(nav(t).getByRole('button')).toHaveCount(2);await expect(t.getByRole('region',{name:'AI 학습 상담',exact:true})).toHaveCount(0);
  await t.evaluate(()=>location.hash='learning');await expect(t.locator('#workspace-heading')).toHaveText('일반 채팅');
  await move(s,'학습 돌아보기');const analysis=s.getByRole('region',{name:'나의 학습 돌아보기',exact:true});
  await expect(analysis.locator('dt').filter({hasText:'학습 상담'}).locator('..').locator('dd')).toContainText('32');
  await expect(analysis.getByRole('article').filter({hasText:'통분'})).toContainText('본인 진술');await expect(analysis.locator('tbody tr')).toHaveCount(7);
  await accessibility(s);await s.screenshot({path:resolve(root,'outputs/ui-verification/desktop-learning.png'),fullPage:true});
  for(const width of [768,390]){await s.setViewportSize({width,height:1000});expect(await s.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();await accessibility(s);await s.screenshot({path:resolve(root,`outputs/ui-verification/learning-${width}.png`),fullPage:true});}
  await s.setViewportSize({width:1440,height:1100});await s.reload();await expect(s.locator('#workspace-heading')).toHaveText('학습 돌아보기');await analysis.getByText('본인 진술',{exact:true}).waitFor();
  await nav(s).getByRole('button',{name:'학습 자료',exact:true}).focus();await s.keyboard.press('Enter');await expect(s.locator('#workspace-heading')).toHaveText('학습 자료');await expect(s.locator('#workspace-heading')).toBeFocused();
  await s.goBack();await expect(s.locator('#workspace-heading')).toHaveText('학습 돌아보기');await s.goForward();await expect(s.locator('#workspace-heading')).toHaveText('학습 자료');
  const docs=s.getByRole('region',{name:'나의 학습 자료',exact:true});await docs.locator('#learning-file').setInputFiles({name:'통합_분수자료.txt',mimeType:'text/plain',buffer:Buffer.from('분수 덧셈\n통분은 공통 분모를 찾아 분모를 같게 만드는 과정입니다. 1/2 + 1/4 = 3/4입니다.')});await docs.getByRole('button',{name:'자료 올리기',exact:true}).click();await docs.getByText('상담에서 참고 가능 · 버전 1',{exact:true}).waitFor({timeout:30000});
  await docs.getByLabel('자료에서 학습 내용 찾기',{exact:true}).fill('분수 덧셈');await docs.getByRole('button',{name:'자료 검색',exact:true}).click();await docs.getByLabel('학습 자료 검색 결과',{exact:true}).getByText('통합_분수자료.txt · 1쪽 · 버전 1',{exact:true}).waitFor();await accessibility(s);
  await move(s,'일반 채팅');const chat=s.getByRole('region',{name:'일반 채팅',exact:true,includeHidden:true}),teacherChat=t.getByRole('region',{name:'일반 채팅',exact:true});await chat.getByText('실시간 연결됨',{exact:true}).waitFor({timeout:15000});await chat.getByRole('button',{name:'연결된 선생님과 대화 시작',exact:true}).click();
  await chat.getByLabel('메시지',{exact:true}).fill('통합 UI 일반 대화');await chat.getByRole('button',{name:'메시지 보내기',exact:true}).click();await teacherChat.getByRole('button',{name:'대화 새로고침',exact:true}).click();await teacherChat.getByRole('navigation',{name:'채팅방 목록',exact:true}).getByRole('button').filter({hasText:'가상 회원'}).first().click();await teacherChat.getByLabel('메시지 목록',{exact:true}).getByText('통합 UI 일반 대화',{exact:true}).waitFor();
  await move(s,'학습 돌아보기');await teacherChat.getByLabel('메시지',{exact:true}).fill('다른 메뉴에서 아직 읽지 않은 대화');await teacherChat.getByRole('button',{name:'메시지 보내기',exact:true}).click();await expect(chat.locator('.message p').filter({hasText:'다른 메뉴에서 아직 읽지 않은 대화'})).toHaveCount(1);
  await teacherChat.getByRole('button',{name:'대화 새로고침',exact:true}).click();const unread=teacherChat.locator('article').filter({hasText:'다른 메뉴에서 아직 읽지 않은 대화'});await expect(unread).toContainText('저장됨');await expect(unread).not.toContainText('읽음');
  await move(s,'일반 채팅');await expect.poll(async()=>{await teacherChat.getByRole('button',{name:'대화 새로고침',exact:true}).click();return unread.textContent();}).toContain('읽음');
  dropEvents=true;await sc.setOffline(true);await s.getByText('인터넷 연결을 확인해 주세요.',{exact:false}).waitFor();await teacherChat.getByLabel('메시지',{exact:true}).fill('연결 복구 뒤 확인할 대화');await teacherChat.getByRole('button',{name:'메시지 보내기',exact:true}).click();await expect(chat.locator('.message p').filter({hasText:'연결 복구 뒤 확인할 대화'})).toHaveCount(0);
  dropEvents=false;await sc.setOffline(false);await chat.locator('.message p').filter({hasText:'연결 복구 뒤 확인할 대화'}).waitFor({timeout:20000});await expect(chat.locator('.message p').filter({hasText:'연결 복구 뒤 확인할 대화'})).toHaveCount(1);
  await accessibility(s);await accessibility(t);
  console.log('PASS UI-01: role/hash/keyboard routes, responsive learning, actual upload/search, hidden-room unread and offline cursor recovery');

  await move(s,'AI 상담');const ai=s.getByRole('region',{name:'AI 학습 상담',exact:true});await ai.getByRole('button',{name:'새 상담 시작',exact:true}).click();control('chat-hold');
  let lost=false;await s.route('**/api/v1/ai/sessions/*/messages',async route=>{if(route.request().method()==='POST'&&!lost){lost=true;await route.fetch();await route.abort('failed');}else await route.continue();});
  await ai.getByLabel('학습 질문',{exact:true}).fill('통분의 뜻을 알려 주세요.');await ai.getByRole('button',{name:'AI에게 질문하기',exact:true}).click();await ai.getByRole('button',{name:'같은 질문 재시도',exact:true}).waitFor();await ai.getByRole('button',{name:'같은 질문 재시도',exact:true}).click();await ai.getByText('질문 1 · 답변 생성 중',{exact:true}).waitFor({timeout:30000});await s.unroute('**/api/v1/ai/sessions/*/messages');
  control('chat-preview');await ai.getByText('AI 답변 미리보기 · 저장 전',{exact:true}).waitFor({timeout:15000});await accessibility(s);await expect(ai.locator('.message small').filter({hasText:'나의 질문'})).toHaveCount(1);await expect(ai.locator('.message small').filter({hasText:/^AI 튜터$/})).toHaveCount(0);
  await move(s,'학습 돌아보기');await move(s,'AI 상담');await ai.getByRole('button',{name:'응답 취소',exact:true}).click();await ai.getByText('질문 1 · 취소됨',{exact:true}).waitFor();control('release');await expect(ai.getByText('AI 답변 미리보기 · 저장 전',{exact:true})).toHaveCount(0);
  control('chat-error');await ai.getByLabel('학습 질문',{exact:true}).fill('분수 덧셈을 다시 설명해 주세요.');await ai.getByRole('button',{name:'AI에게 질문하기',exact:true}).click();await ai.getByText('질문 2 · 답변 생성 실패',{exact:true}).waitFor({timeout:60000});await ai.getByRole('button',{name:'질문 2 다시 쓰기',exact:true}).click();await expect(ai.getByLabel('학습 질문',{exact:true})).toHaveValue('분수 덧셈을 다시 설명해 주세요.');control('release');
  await ai.getByRole('button',{name:'AI에게 질문하기',exact:true}).click();await ai.getByText('질문 3 · 답변 저장됨',{exact:true}).waitFor({timeout:30000});await ai.getByText('참고 자료 확인',{exact:true}).click();await ai.getByText('[자료1] 통합_분수자료.txt · 1쪽',{exact:true}).waitFor();await accessibility(s);await s.screenshot({path:resolve(root,'outputs/ui-verification/ai-states.png'),fullPage:true});
  await move(s,'학습 기억');const memories=s.getByRole('region',{name:'나의 학습 기억',exact:true});await memories.getByText('대화 근거 1건',{exact:true}).click();await memories.getByRole('button',{name:'상담 근거 열기',exact:true}).click();await expect(s.locator('#workspace-heading')).toHaveText('AI 상담');await ai.getByText('통분이 어려워요.',{exact:true}).waitFor();await move(s,'학습 기억');await memories.getByRole('button',{name:'기억 수정',exact:true}).click();await memories.getByLabel('학습 기억 수정',{exact:true}).fill('통분이 아직 어려워요.');await memories.getByRole('button',{name:'수정 저장',exact:true}).click();await memories.getByText('직접 수정',{exact:true}).waitFor();await move(s,'학습 돌아보기');await analysis.getByText('본인 진술',{exact:true}).waitFor({timeout:20000});await move(s,'학습 기억');await memories.getByRole('button',{name:'기억 삭제',exact:true}).click();await memories.getByRole('button',{name:'기억 삭제 확인',exact:true}).click();await memories.getByText('아직 저장된 학습 기억이 없습니다.',{exact:true}).waitFor();await move(s,'학습 돌아보기');await analysis.getByText('현재 유효한 어려움 기록이 없습니다.',{exact:true}).waitFor();
  console.log('PASS UI-02: lost ACK same-ID dedup, stored/preview distinction, cancel, failure retry, citation and personal memory correction/deletion analysis');

  await s.route('**/api/v1/learning/overview',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}));await analysis.getByRole('button',{name:'분석 새로고침',exact:true}).click();await analysis.getByRole('alert').waitFor();await expect(analysis.locator('.learning-stats')).toHaveCount(0);await s.unroute('**/api/v1/learning/overview');await analysis.getByRole('button',{name:'분석 새로고침',exact:true}).click();await analysis.locator('.learning-stats').waitFor();
  await move(o,'학습 돌아보기');await expect(o.locator('.learning-stats').first()).not.toContainText('32');await expect(o.getByRole('region',{name:'어렵다고 표현한 개념',exact:true})).toContainText('현재 유효한 어려움 기록이 없습니다.');
  await s.keyboard.press('Control+Home');await s.getByRole('link',{name:'주요 콘텐츠로 건너뛰기',exact:true}).focus();await s.keyboard.press('Enter');await expect(s.locator('#workspace-heading')).toBeFocused();
  expect(await s.evaluate(()=>localStorage.length+sessionStorage.length)).toBe(0);expect(errors).toEqual([]);
  console.log('PASS UI-03: unavailable overview clears stale metrics, foreign-user isolation, skip-link focus and no page/storage errors');
 }finally{
  control('release');for(const context of contexts){for(const c of await context.cookies())if(c.name==='TUTOR_REFRESH')data.families.push(c.value.slice(0,36));await context.close();}writeFileSync(file,JSON.stringify(data));
 }
});

test('사용자 전환 뒤 이전 분석·담당 관계 응답을 표시하지 않는다',async({context,page})=>{
 test.setTimeout(60000);const data=JSON.parse(readFileSync(file,'utf8'));
 let release!:()=>void,entered!:()=>void,relationEntered!:()=>void,overviewDone!:()=>void,relationDone!:()=>void;const held=new Promise<void>(r=>release=r),ready=new Promise<void>(r=>entered=r),relationReady=new Promise<void>(r=>relationEntered=r),overviewFinished=new Promise<void>(r=>overviewDone=r),relationFinished=new Promise<void>(r=>relationDone=r);let firstOverview=true,firstRelation=true;
 await page.route('**/api/v1/learning/overview',async route=>{if(!firstOverview)return route.continue();firstOverview=false;const result=await route.fetch();expect((await result.json()).sessions.total).toBeGreaterThan(1);entered();await held;await route.fulfill({response:result});overviewDone();});
 await page.route('**/api/v1/relationships',async route=>{if(!firstRelation)return route.continue();firstRelation=false;const result=await route.fetch();relationEntered();await held;await route.fulfill({response:result});relationDone();});
 try{
  await login(page,data.studentEmail,data.password);await relationReady;await move(page,'학습 돌아보기');await ready;
  await page.getByRole('button',{name:'로그아웃',exact:true}).click();await page.getByLabel('이메일',{exact:true}).fill(data.otherEmail);await page.getByLabel('비밀번호',{exact:true}).fill(data.password);await page.getByRole('button',{name:'로그인',exact:true}).click();await nav(page).waitFor();await move(page,'학습 돌아보기');await page.locator('.learning-stats').waitFor();
  release();await Promise.all([overviewFinished,relationFinished]);await page.evaluate(()=>new Promise<void>(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
  await expect(page.locator('.learning-stats dd').first()).toHaveText(/^1\s*열린 상담/);await move(page,'내 정보·담당 관계');await expect(page.getByRole('region',{name:'내 계정',exact:true})).not.toContainText('연결된 선생님');await expect(page.getByRole('region',{name:'내 계정',exact:true})).toContainText(data.otherEmail);
  console.log('PASS UI-04: held prior-user overview and relationship responses are discarded after logout/account switch');
 }finally{
  release();for(const c of await context.cookies().catch(()=>[]))if(c.name==='TUTOR_REFRESH')data.families.push(c.value.slice(0,36));writeFileSync(file,JSON.stringify(data));
 }
});
