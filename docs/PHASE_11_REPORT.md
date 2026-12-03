# 11단계 통합 UI 및 학습 분석 작업 보고

2026-12-03, Java21, TUT-14/WBS11.01~11.05/TUT-92~96. [구현 계약](INTEGRATED_UI_IMPLEMENTATION.md)을 코드 전에 작성했다. 10단계는 [PR11](https://github.com/shinohshim-cyber/TutorService/pull/11)/develop deb90d6으로 완료했다.

## 구현 내용

학생의 일반 채팅·AI 상담·기억·자료·학습 돌아보기·계정/담당 관계 메뉴를 나누고 선생님은 담당 일반 채팅과 계정만 이용한다. 허용 화면 hash/새로고침·키보드/콘텐츠 건너뛰기·focus와 반응형 레이아웃을 적용한다. WS/AI 이벤트를 소유한 ChatPanel과 AI 상태는 메뉴 이동 때 유지하되 숨겨진 일반 대화의 읽음/스크롤을 차단하고 복귀/오프라인 복구 때 현재 원본을 재조회한다.

Spring overview는 본인 상담/작업·한국 시간 최근7일 질문 등록 기준 현재 완료·유효 기억/충돌·자료 상태·source/revision/TTL을 검증한 개인 관찰과 자체 작성 개념 관계를 반환한다. 첫 페이지 길이로 전체 수치를 표시하지 않는다. 일반 채팅/본문/이메일·학생 비교/성적/능력 추론을 수집하지 않으며 Neo4j/모델 호출·새 DDL/기억을 만들지 않는다. 학습 분석의 오류·갱신/빈 상태와 정정/삭제 관리 연결, 기억의 상담 근거 확인을 제공한다.

AI preview는 현재 DB 작업 attempt/fence/generation과 일치할 때만 표시한다. 상태 갱신 실패 안내·취소·ACK 유실의 같은 ID 재시도·실패 질문 다시 쓰기를 제공한다. 이전 사용자의 늦은 분석/관계 응답을 차단한다.

## 변경 파일

learning Overview Repository/Service/Controller, React Workspace/LearningPanel·main/ChatPanel/AiPanel/MemoryPanel/style, 고정 Playwright/axe/Node 타입 의존성 및 lock·설정/tests, verify-ui.py와 private 모델 fixture/CI, 관련 요구사항·API/DB/보안/실행·테스트 문서.

## 실제 검증

진행 중이며 실패·미실행을 통과로 기록하지 않는다. 초기 Java21 build/JUnit15와 frontend TypeScript/production build가 통과했다. Playwright/axe1.65.2/4.14.1·Node24 타입 정의24.19.4를 고정하고 테스트 코드/설정까지 타입 검사한다.

첫 실제 HTTP/PG 검증에서 자료 상태 집계의 GROUP BY에 서로 다른 bind parameter를 비교한 오류를 발견했다. 집계 열 위치로 수정 후 재검증하며 초기 실패를 통과로 세지 않는다. 해당 실행의 소유 가상 데이터/체크포인트를 정리하고 실제 모델 설정을 복구했다.

실제 API 재검증은 본인/교사/타 학생 범위·본문/이메일 비포함·30개 페이지보다 큰 전체 집계·한국 시간 날짜 경계·유효 관찰과 삭제 상담 제외를 통과했다. 첫 axe 실행은 보조 텍스트의 명도 대비 부족을 확인해 실패했다. 색상과 focus 표시를 보완하고 전체 여정을 다시 검증한다. 검사에서 실패한 항목을 무시/비활성화하지 않는다.

명도 대비 보완 후 학생/교사 메뉴·분석1440/768/390px·키보드/hash·실제 업로드/검색 접근성 검사와 사용자 전환 뒤 지연된 개인 분석/관계 응답 차단을 통과했다. 숨긴 일반 채팅을 검사하는 테스트가 기본 role selector에서 제외되어 중단돼 includeHidden을 명시했다. 전체 여정은 재검증 중이며 부분 통과를 전체 완료로 기록하지 않는다.

일반 메시지 본문과 목록 미리보기의 같은 텍스트를 검사하던 selector는 메시지 목록 안으로 한정했다. 기억 정정 뒤 비동기 관찰 투영 대기를 빈 분석으로 오해하지 않도록 pending 표시와 최대5회 재조회/수동 갱신을 추가했다. 최종 로컬 verify-ui.py에서 API와 UI2여정을 PASS했다(58.6초의 작은 fixture, 운영 성능 아님). UI-01 역할/hash/키보드·읽음/오프라인 복구, UI-02 ACK 유실 멱등/preview·취소·실패 재작성/인용·기억 정정/삭제, UI-03 오류 시 stale 집계 비움·본인 범위·skip link·브라우저 storage 비사용, UI-04 사용자 전환 뒤 이전 분석/관계 응답 차단을 확인했다. 학생 분석1440/768/390과 AI 상태 캡처를 직접 확인했고, axe WCAG2A/AA/2.1AA 태그 검사에서 violation0·가로 넘침/page error0을 확인했다. 가상 자격정보/소유 데이터·체크포인트를 정리하고 실제 모델 설정을 복구했다. Windows Python66 PASS/1 SKIP(Linux flock)을 확인했다.

최종 Java21 build/JUnit15·frontend 앱/테스트/설정 타입 검사/production build와 환경 검증을 통과했다.9개 healthy·내부 포트 비공개·pgvector/DB 역할·독립 Redis/Neo4j·재시작 후 Flyway1~11 각1건을 확인했다.237소스/비밀11·Markdown37 UTF-8/상대 링크/코드블록·diff check와 가상 자격정보 제거를 통과했다. 동일 head의 Linux 전체/기존 회귀/신규 UI 필수 CI와 develop 정상 병합을 PR/Jira에 연결한 뒤 완료 처리한다.

자체 검토에서 pending 미리보기의 부모 opacity가 작은 글자 대비를 낮출 수 있음을 확인했다. 흐리기 대신 점선 테두리/저장 전 label로 구분하고 preview가 활성인 상태의 axe 검사도 추가해 검증한다.

## 제약·다음 작업

개인 활동 수치는 현재 보관 중인 원본의 현황이며 성적·학습 효과·취약점 진단이 아니다. 개념/신뢰도는 자체 작성 카탈로그와 본인 진술의 참고값이다. 자동 접근성 검사/가상 모델 E2E를 운영 접근성 인증·모델 의미 품질로 일반화하지 않는다. 최종 운영 부하·백업 복구·보안 검증은12단계이며 이번 단계 완료 후 별도 사용자 확인을 받아 진행한다.
