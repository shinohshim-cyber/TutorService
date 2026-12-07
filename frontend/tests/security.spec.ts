import {test,expect} from '@playwright/test';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
const file=resolve('../outputs/ui-verification/fixture.json');

for(const delay of ['csrf','refresh'] as const)test(`대기 중인 이전 계정 변경 요청을 새 계정으로 실행하지 않는다: ${delay}`,async({context,page:a})=>{
 test.setTimeout(60000);const data=JSON.parse(readFileSync(file,'utf8')),b=await context.newPage();let otherAccess='';
 let releaseLogin!:()=>void,loginEntered!:()=>void,releaseCsrf!:()=>void,csrfEntered!:()=>void;
 const loginHeld=new Promise<void>(r=>releaseLogin=r),loginReady=new Promise<void>(r=>loginEntered=r),csrfHeld=new Promise<void>(r=>releaseCsrf=r),csrfReady=new Promise<void>(r=>csrfEntered=r);
 let csrfDone!:()=>void;const csrfFinished=new Promise<void>(r=>csrfDone=r);let held=false,writes=0;
 try{
  await a.goto('/');await b.goto('/');console.log('SEC stage anonymous');
  await b.route('**/api/v1/auth/login',async route=>{const result=await route.fetch();otherAccess=(await result.json()).accessToken;loginEntered();await loginHeld;await route.fulfill({response:result});});
  await b.getByLabel('이메일',{exact:true}).fill(data.otherEmail);await b.getByLabel('비밀번호',{exact:true}).fill(data.password);await b.getByRole('button',{name:'로그인',exact:true}).click();await loginReady;console.log('SEC stage login held');
  await a.getByLabel('이메일',{exact:true}).fill(data.studentEmail);await a.getByLabel('비밀번호',{exact:true}).fill(data.password);await a.getByRole('button',{name:'로그인',exact:true}).click();
  await a.getByRole('region',{name:'일반 채팅',exact:true}).getByText('실시간 연결됨',{exact:true}).waitFor({timeout:20000});console.log('SEC stage first account ready');
  await a.getByRole('navigation',{name:'학습 공간 메뉴',exact:true}).getByRole('button',{name:'내 정보·담당 관계',exact:true}).click();
  await a.route('**/api/v1/users/me',async route=>{if(route.request().method()!=='PATCH')return route.continue();writes++;if(delay==='refresh'&&writes===1)return route.fulfill({status:401,contentType:'application/json',body:'{}'});await route.continue();});
  await a.route('**/api/v1/auth/'+(delay==='csrf'?'csrf':'refresh'),async route=>{if(held)return route.continue();held=true;const result=await route.fetch();csrfEntered();await csrfHeld;await route.fulfill({response:result});csrfDone();});
  await a.getByLabel('이름',{exact:true}).fill('이전계정초안');await a.getByRole('button',{name:'이름 저장',exact:true}).click();await csrfReady;console.log('SEC stage csrf held');
  const switched=a.waitForFunction(email=>document.querySelector('[aria-label="내 계정"]')?.textContent?.includes(email),data.otherEmail);
  releaseLogin();await switched;console.log('SEC stage account switched');releaseCsrf();await csrfFinished;console.log('SEC stage csrf released');
  // Wait for the old intent to settle, then verify server state through fresh authentication.
  await expect(a.getByRole('button',{name:'이름 저장',exact:true})).toBeEnabled();console.log('SEC stage mutation settled');
  expect(writes).toBe(delay==='csrf'?0:1);await expect(a.getByRole('region',{name:'내 계정',exact:true})).toContainText(data.otherEmail);
  const profile=await context.request.get('/api/v1/users/me',{headers:{Authorization:'Bearer '+otherAccess},timeout:10000});expect(profile.status()).toBe(200);expect((await profile.json()).name).toBe('가상 회원');
  console.log('PASS SYS security: prior-account mutation is discarded across CSRF wait and concurrent-tab login');
 }finally{
  releaseLogin();releaseCsrf();for(const c of await context.cookies().catch(()=>[]))if(c.name==='TUTOR_REFRESH')data.families.push(c.value.slice(0,36));writeFileSync(file,JSON.stringify(data));
 }
});
