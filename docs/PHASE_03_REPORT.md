# 3단계 일반 채팅 결과

기준일 2026-11-30(Asia/Seoul). 에픽 [TUT-6](https://gad03302.atlassian.net/browse/TUT-6), WBS03.01~03.10/TUT-37~46. 작업 브랜치는 `feature/TUT-37-general-chat`, PR base는 develop이다. 필수 CI·병합 근거는 Jira와 해당 PR에 연결하며 그 전에 완료 상태로 변경하지 않는다. Java21을 유지하고 AI 채팅·기억/RAG는 구현하지 않았다.

## 구현 내용

- 활성 담당 관계별 방1개, 참여자·순번·원본 메시지·읽음의 Flyway V3 및 REST API. 같은 키 동시 전송은 원본1건, 다른 payload는409, 같은 방 답변만 허용한다.
- 원본·Outbox·알림을 같은 PostgreSQL 트랜잭션에 저장한다. Redis Streams의 재시도·lease·pending 복구와 DB 이벤트 처리 기록으로 중복을 수렴한다. WS 전달은 at-least-once이며 재접속의 원본은 DB다.
- JWT CONNECT, 본인 user queue 구독, SEND 목적지 및 매 전달의 현재 권한을 검증한다. 만료·family 회수·관계 해제·탈퇴 시 연결을 닫는다. Origin/query token/프레임/연결 수 제한과 비밀정보 없는 오류를 적용한다.
- 서명된 before/after cursor, 읽음 단조 증가·unread, 연결별 Redis TTL presence, 수신자 알림 조회/읽음을 제공한다.
- React 최소 채팅 화면: 방/메시지, 전송 중·확정·실패/같은 키 재시도, 답변·읽음·알림·접속 상태·이전 대화와 누락 복구. 계정/담당 관계 화면은 상단 버튼으로 접근한다.
- 인증 GET이 CSRF cookie를 지우는 경합을 보완하고 기존 CSRF/Origin 거절 검증을 유지했다. Nginx 로그는 query를 제외하고 STOMP 원문 로그를 비활성화했다.

## 변경 파일

| 영역 | 주요 경로 및 목적 |
| --- | --- |
| Backend 채팅 | `backend/src/main/java/com/tutorservice/chat/` controller/service/repository/entity/DTO, cursor·STOMP 설정/연결 레지스트리 |
| 공통 | `common/outbox/`, `common/presence/`, `common/events/`, `notification/`: 전달·접속·권한 회수·알림 |
| 인증/관계 | `identity/security/AuthVerifier.java`, `SecurityConfig.java`, `RefreshStore.java`, `MemberService.java`, `RelationshipService.java`: 현재 인증·연결 회수·CSRF 회귀 보완 |
| DB/빌드 | `backend/src/main/resources/db/migration/V3__general_chat.sql`, application.yml, build.gradle, Gradle lock/SHA, Dockerfile |
| Frontend | `frontend/src/ChatPanel.tsx`, main.tsx, api.ts, style.css, nginx.conf, vite.config.ts, package.json/package-lock.json |
| 검증/CI | `backend/src/test/java/com/tutorservice/chat/ChatPolicyTest.java`, `scripts/verify-chat.py`, verify-auth.py, verify-environment.py, `.github/workflows/environment.yml` |
| 문서 | README, AGENTS, API_SPEC, DATABASE, CHAT_DESIGN, CHAT_IMPLEMENTATION, AUTH_DESIGN, SECURITY, LOCAL_SETUP, TASKS, TEST_PLAN, 본 보고 |

## 실제 검증 결과

Java21 build/JUnit6개 실패0, frontend typecheck/Vite 및 Docker 빌드, 실제 인증 회귀 전체, 채팅10개 통합 검증 그룹을 통과했다. 채팅은 동시 방 생성·멱등 저장·reply 범위, DB rollback, XADD 장애, XACK 장애 후 backend 재시작, 토큰/관계/탈퇴 회수와 로그·AI 경계를 포함한다. 상세 명령·수용 기준은 [TEST_PLAN](TEST_PLAN.md)의3단계 기록을 따른다.

`python scripts/verify-environment.py`도 통과했다. 서비스7개 healthy·DB/AI 비공개 포트·API·pgvector·DB 역할·Redis JSON/Query·Neo4j 인증 및 Spring 재시작 후 Flyway1/2/3 각1건 유지를 확인했다.

Chrome headless의 별도 학생/선생님 컨텍스트에서 양방향 실시간 대화·답변·읽음·새로고침·오프라인 이력 복구·프로필 변경을 확인했다. JS 오류0, Web Storage 미사용, 데스크톱1440px/모바일390px 가로 넘침 없음을 확인했다. 화면에는 가상 대화만 사용하고 생성한 계정·자격정보 파일은 정리했다. 브라우저 검증은 로컬 수행이며 CI 자동화와 동일하다고 주장하지 않는다.

기존 인증 테스트의 CSRF cookie 유지 회귀를 추가하고 부정 요청 거절을 재확인했다. 테스트는 소유 UUID만 정리하며 Redis ACL은 finally에서 원복한다. 운영 데이터·다른 프로젝트 볼륨을 초기화하지 않았다. 필수 원격 `build-and-integration`의 실제 결과와 merge SHA는 Jira/PR을 최종 근거로 삼는다.

Git 대상125개 파일에서 로컬 비밀정보8개의 원문이 포함되지 않음을 확인했다. Markdown21개의 UTF-8·코드 블록 균형·상대 링크, `git diff --check`와 브라우저 가상 자격정보 파일 제거를 확인했다. 이 검사는 전체 운영 보안 검증을 대신하지 않는다.

## 제약 및 미실행 항목

- 단일 Spring replica/simple broker 기준이다. 다중 replica는 user destination 전달과 consumer 소유권을 재설계해야 한다. 영구 저장의 멱등성과 네트워크의 exactly-once 전달을 혼동하지 않는다.
- 최소 UI의 방·관계·알림은 첫100건이다. API cursor와 메시지 이전 대화/복구는 지원하며 전체 대규모 목록·접근성 UI는11단계에서 확장한다.
- 계정 탈퇴는 인증·관계·화면 접근을 차단하고 프로필을 익명화한다. 원본 채팅과 백업의 물리 삭제/보관 기간·Outbox/processed 정리 정책은 실제 데이터 운영 전12단계에서 확정·검증해야 한다. 전체 삭제 완료로 해석하지 않는다.
- 50명 부하, 운영 장애/백업 복원, 운영 TLS·개인정보 보관 검증은 미실행이다. AI 원본·기억·Vector RAG·GraphRAG는 이번 범위에서 제외한다.
- GitHub for Atlassian 자동 개발 패널 연결·자동 상태 전이는 미검증이다. 실제 PR/검증 링크와 Jira 수동 상태로 추적한다.

## 다음 작업

사용자 확인 후 4단계 AI 기본 채팅을 진행한다. 학생 전용 session/thread, Spring 외부 API와 내부 FastAPI/LangGraph/Ollama 경계, 원본 이력과 최소 상담 UI를 구성한다. 한국어 가상 질의·학생 범위·모델 오류·timeout이 완료 기준이다. 비동기 작업/취소/직렬화는5단계, 기억은6단계 이후에 진행한다.
