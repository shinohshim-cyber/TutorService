# 테스트 및 완료 기준

## TUT-99 AI 프로세스 권한 제한

[실제 적용/복구 계약](AI_RUNTIME_HARDENING.md)을 따른다. 보안 단위시험은44개(기존38+권한/커널/복구 경계6)다. 약한 config·추가 cap·NNP false/conflict·real/effective/saved/fs UID/GID·5개 cap 집합·누락/잘못된 커널 값·변경된 이미지/volume/비AI ID·불완전 data 서비스·잘못된 recovery path/override hash를 거절한다. `verify-ai-hardening.py`는 실제 AI3개 PID1/exec/child 상태와 권한 동작을 확인하며 CI 시작 및 fixture 복구/50명 시험 뒤 다시 실행한다. 로컬은 실제3개 적용 뒤9개 AI 통합 명령과 최종 권한·9서비스 healthy/리소스 보존을 확인한다. capability 제한은 CVE 수정·실제 모델 품질/부하 시험으로 취급하지 않는다.

## TUT-99 후보 High 공급자·실행 영향 검토

[단일 후보 계약](AI_CANDIDATE_HIGH_REVIEW.md)을 따른다. `python -m unittest discover -s scripts/tests -p 'test_security_*.py' -v`의38개 시험은 기존31개에 단일 이미지/adoption/scope·raw/SBOM hash·플랫폼 ID/집계/빈 SBOM·DB 만료/불일치·OS/패키지 무결성·open/누락 거절·수정 binary의 source 계열 검증·source ELF 실제 소유권·정확한 GNU Info 누락만 허용하는7개를 더한다. `review-ai-candidate-high.py --label <고유이름>`은 raw62개 전부를 처리하고 차단이 남으면 exit1로 종료한다. 수집 완료와 보안 통과를 구분한다. 공개 근거는8개 입력/참조 무결성 검증으로 확인한다. runtime/앱/패키지가 동일하므로 기존 로컬9통합 명령을 반복하지 않으며 최신 head 필수 CI를 확인한다.

## TUT-99 격리 AI 후보 실제 통합

[격리 실행 계약](AI_CANDIDATE_INTEGRATION.md)을 따른다. `python -m unittest discover -s scripts/tests -p test_candidate_isolation.py -v`는 불완전 scope·원래 .env/다른 nonce·잘못된 manifest·상속된 비밀정보/Compose 설정·build/pull/delete·외부/기존 volume·임의 bind·변경된 원래 이미지/volume 복구를 거절한다. `verify-ai-candidate.py --image <로컬 runtime 이미지>`는 별도 가상 DB/Redis/Neo4j에서 기존9개 통합 명령을 실행하고 finally에서 원래 컨테이너/이미지/volume ID 및 healthy를 확인한다. 후보의 모델 응답은 프로토콜 fixture이며 실제 LLM 품질/부하·보안 통과를 주장하지 않는다.

## TUT-99 보안 차단 후속 검증

[후속 계약](SECURITY_FOLLOWUP_20261207.md)에 따라 scanner 실패 exit code/오류 파일·프로젝트 scratch/cwd, 삭제되거나 다른 이미지 ID의 fail-closed 거절을 검사한다. 보안 검사/공급자 거절28개와 공개 근거 직렬화/무결성3개, 총31개를 실행한다. 공식 OpenSSL 세 패키지의 정확한 수정 버전·같은 OS/Neo4j5.26·기존 볼륨 보존과 환경/GraphRAG 장애 복구/UI4여정을 검증한다. 격리 Python3.12 후보의 해시 고정 의존성·Linux125시험은 network none/read-only/tmpfs/자원 제한으로 별도 실행한다. dev 포함 후보와 제품 이미지를 같은 범위처럼 비교하지 않는다. 최신 전체 raw의 범위/이미지·입력 hash/DB72시간을 다시 검사하며, 기능 CI 성공과 취약점 게이트·공급자 근거 만료는 구분한다.

## AI MVC 역할 분리(TUT-106)

[AI MVC 계약](AI_MVC_REFACTOR.md)에 따라 Python 전체 시험과 test_mvc_routes/boundaries/transactions를 실행한다. 13경로/보호11개·동일 service_auth·JWT scope/bodyHash·기존 크기/Schema·응답 필터링 없음·disabled memory503/인증 우선·정식 Service·Schema 경로 사용을 검증한다. 추가로 startup 중간 실패/종료 오류의 자원 정리, 한 PG connection의 saver-await/두 번째 guard/stage·거절 시 rollback, Neo4j 단일 투영 트랜잭션/오래된 version·충돌·ID 충돌 시 미게시를 검사한다. 새 계층 경계는 AST 선언/쿼리 리터럴 검사이며 모든 동적 실행 경로의 증명이 아니다. Windows의 Linux flock 건너뜀은 Linux CI에서 실행하고, 실제 AI/단기·Context/장기 기억/RAG/Graph/모델 잠금/UI를 순차 회귀한다.

## MVC 1차 구조 개선(TUT-105)

[MVC 계약](MVC_REFACTOR.md)에 따라 JUnit의 MvcArchitectureTest/MvcJsonContractTest/MvcServiceMappingTest로 Controller 선언의 영속화 의존·이번 응답의 Object/Map/Service 내부 타입 회귀를 거절한다. JSON 중첩 필드/배열/null cursor/큰 long 집계와 공개 필드만 매핑되는지, 학생/현재 인증 실패 시 집계/Graph 조회가 차단되는지 검증한다. 이는 필드·생성자·메서드 선언 의존 검사이며 모든 런타임 의존성/메서드 본문의 자동 증명은 아니다. Java21 strict build와 기존 인증/일반 채팅/AI/Graph/분석·UI 회귀 및 새 head 필수 Linux CI를 확인한다. 실제 결과와 한계는 MVC_REFACTOR의 진행 기록에 남긴다.

## 12단계 진행 중

`python scripts/verify-runtime-minimal.py`는 Java21/PG17 고정 베이스와 새 실행 이미지의 전체 런타임 파일 hash·native 의존성을 대조한다. backend curl/libcurl 및 PG GPG/SQLite 제거 범위를 검증하고 AI Python SQLite는 그대로 작동해야 한다. 실제 서비스 볼륨/비밀값을 주입하지 않는 nonce 컨테이너만 사용한다. 제거에 따른 실제 환경·인증/채팅·AI·Vector RAG는 순차 회귀하고 원본 SBOM/공급자 판정을 다시 수행한다.

TUT-99 공급자 판정은 [별도 계약](SECURITY_ASSESSMENT.md)을 따른다. `python -m unittest discover -s scripts/tests -p 'test_security_*.py' -v`로 원본 범위8개와 근거 판정18개를 검증한다. 다른 이미지/만료/변경된 hash·no-dsa·불명 OVAL/host 조건·잘못된 파일 무결성·부분 라이브러리 업그레이드·공지 범위 변경은 자동 예외가 될 수 없다. 실제 OpenSCAP은 Ubuntu inventory true와 취약 버전 메타데이터 positive control true를 요구한다. raw와 assessment 중 하나라도 수집 실패 또는 보안 차단이면 완료로 기록하지 않는다.

TUT-99 추가 검증은 [보안 패치 계약](SECURITY_REMEDIATION.md)을 따른다. `python -m unittest discover -s scripts/tests -p test_security_inventory.py -v`의8개 시험으로 검사 대상 누락/중복·보고서 충돌·외부 제외 주입·필터/DB 검증 해제를 거절한다. `verify-redis-image-compat.py`는 nonce 전용 volume에서 기존→최종 패치→기존 Redis의 AOF/RDB·JSON/Search·Streams PEL reclaim/ACK·쓰기와 정리를 확인한다. 이 두 검증을 필수 Linux 기능 CI에 포함한다. 실제 실행 이미지·frontend dev 의존성 전체 SBOM/Grype 검사는 별도 보안 게이트이며, 기능 CI의 성공을 취약점 해소로 기록하지 않는다.

[최종 검증 계약](FINAL_VERIFICATION_PLAN.md)과 [진행 기록](PHASE_12_REPORT.md)을 따른다. 사용자 운영 범위는 개발·검증 전용/가상 데이터다. source와 실제 이미지의 SBOM·취약점,50명 REST/WS·AI queue/자원, 최신 삭제 ledger 우선 복원과 전체 회귀를 검증한다. 발견한 계정 전환 CSRF/refresh 경합은 frontend/tests/security.spec.ts로 회귀한다. 실패/미실행은 통과로 기록하지 않는다.

채팅 지연 보완은 [측정 기록](CHAT_PERFORMANCE.md)을 따른다. OutboxPublishTest의 부분 XADD/정산 DB 실패와 실제 verify-chat.py의 소비 중간 rollback→pending 재처리, 기존 XACK 장애/재시작·인증/관계 회수·cursor/중복/로그를 확인한다. 동일50명 부하의 JSON label별 비교에서 표본·누락/중복·지연과 목표 미달을 함께 기록한다.

## 11단계 현재 검증

TUT-14/TUT-92~96. [통합 UI 계약](INTEGRATED_UI_IMPLEMENTATION.md)에 따라 verify-ui.py와 frontend/tests/workspace.spec.ts로 실제 HTTP/PG의 scope·전체 집계/날짜·삭제와 역할별 메뉴/hash·키보드·읽음/오프라인 cursor·AI ACK 유실/preview/취소/재시도·자료/근거·기억 정정/삭제·분석 오류/접근성을 검증한다. 자동 axe 검사와1440/768/390px 캡처는 운영 접근성 인증을 대신하지 않는다. 로컬 API와 E2E2개(58.6초, fixture)·1440/768/390/axe0·Java21 JUnit15·앱/테스트 TypeScript/production build·Windows Python66 PASS/1 SKIP·9서비스/재시작 Flyway1~11·237소스/비밀11/Markdown37 점검을 통과했다. 실패/수정과 Linux 필수 CI/병합 최종 근거는 [11단계 보고](PHASE_11_REPORT.md)와 PR/Jira에 기록한다.

## 10단계 현재 검증

TUT-13/TUT-86~91. `verify-graph.py`는 실제 PG/Neo4j schema 재적용·strict DTO·투영 멱등/역순/충돌/tombstone·2hop/ACL·WEAKNESS provenance·worker context·stale guard·오염 scope·중단/복구·삭제 전파를 검증한다. 모델 fixture 결과와 `--live` 결과를 구분하며 작은 표본의 선수 자료 적중을 운영 품질/SLA로 일반화하지 않는다. Java21 JUnit15·Windows pytest66 PASS/1 SKIP·TypeScript/production build는 통과했다. 프로토콜 fixture 기반 실제 Neo4j/PG 신규 통합은 통과했고 실제 bge-m3/gemma4 통합·투영 지연/탈퇴 사례도 통과했다. UI1440/390의 검색 전환·선수 개념/본인 진술·기존 자료/AI 여정도 통과했다. Linux 전체/기존 통합 회귀·필수 CI 결과는 실행 후 [10단계 보고](PHASE_10_REPORT.md)에 기록한다.

## 9단계 현재 검증 기록

2026-12-02 착수,2026-12-03 모델 메모리 보완. TUT-12/TUT-80~85, [구현 계약](VECTOR_RAG_IMPLEMENTATION.md)과 [9단계 보고](PHASE_09_REPORT.md)을 따른다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 | Gradle build/JUnit13개 PASS. 업로드 형식/경로/UTF-8·실제 크기, 유한 비영1024차원 검증 추가 |
| Python | Windows62 PASS/1 SKIP. PDF 본문/active/encrypted/OCR·타입/민감/크기·한국어/이모지 청킹/offset/overlap·자료 budget/가짜 label·이전 요약/대화 label 제거의 실제 모델 입력·격리 parser timeout kill·provider 차원/NaN/zero/digest·disabled slot 검증. Linux flock 시험은 CI에서 실행 |
| frontend | typecheck/production build PASS |
| 실제 PG/HTTP·프로토콜 모형 | verify-rag.py PASS. 수집·SQL ACL/공유/회수·revision·PDF/원문·원자 게시 rollback·late embed delete·SIGKILL lease 복구·차원/프로필 거절·주입/가짜 인용·stale FastAPI/모든 head·탈퇴 정리 |
| 실제 모델 | 메모리 보완 후 verify-rag.py --live PASS. bge-m3/1024·현재 근거+gemma4:e2b 한국어3/4/[자료1]·54.45초.7질의 recall@5=1.0, 단일 답변 근거1/1, 관측 최대 검색4.906초. 작은 fixture이며 p95/SLA 아님 |
| 공유 모델 잠금 | 실제 ai-service holder→ai-worker BLOCKED, 소유 helper SIGKILL 후 ACQUIRED, 가상 marker 제거. 프로세스 종료 뒤 stale lock 없음 |
| Chrome UI | PASS, 업로드/수집/검색·공유/회수·AI 인용 원문·교체/재인덱싱/삭제/reload·교사 제외,1440/390px·가로 넘침/page error/storage 토큰 없음. 자료/답변 화면 직접 확인 |
| 환경/소스 | PASS,9개 healthy·내부 포트 비공개·pgvector/DB 역할·Redis JSON/Query·Neo4j·Spring 재시작 Flyway1~10 각1건.213소스/비밀11개 원문 없음, Markdown33개/UTF-8/상대 링크/코드블록·diff check·가상 자격정보 정리 |

메모리/페이징 부족과 Compose 들여쓰기 오류로 중단된 검증은 통과로 세지 않았다. 가상 UUID/원문만 사용하고 복구 시 확인된 fixture만 정리했다. 모델 파일·운영/타 프로젝트 볼륨은 삭제하지 않았다. 최종 브라우저·환경·필수 CI/병합 증거는 단계 보고/PR/Jira에 기록한다.

## 8단계 현재 검증 기록

2026-12-02, TUT-11/TUT-73~79. [LONG_MEMORY_DESIGN](LONG_MEMORY_DESIGN.md), [PHASE_08_REPORT](PHASE_08_REPORT.md)을 따른다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 Gradle build/JUnit | PASS,11개. 민감 원문·UTF-8 360바이트·정규화 fingerprint/type 분리·유형별 TTL/나이 감쇠 포함 |
| Python pytest | PASS,46개. LangGraph 정확한 원문 추출/개인정보 제외·지원하지 않는 추론 제외·기억 포함 budget·완료 ACK 유실 동일 fence 재전송 추가 |
| frontend build | PASS, typecheck/production build |
| 실제 Chrome UI | PASS, 상담 종료/추출/목록/수정/reload/삭제·교사 제외·1440/390px·가로 넘침/page error/storage 토큰 없음, 두 화면 직접 확인 |
| 환경/소스 | PASS,9개 healthy·비공개 내부 포트·DB 역할/pgvector·Redis JSON/Query·Neo4j·Spring 재시작 Flyway1~9 각1건.191소스파일/비밀11개 원문 없음, Markdown31개/상대 링크/코드블록·diff check·가상 자격정보 제거 |
| 실제 Ollama+장기 기억 | PASS, 다른 상담의 검색 기억/job_refs 포함·한국어3/4 답변·승인 head 저장.67.44초/265바이트, prompt207/출력98/추정938≤2560·num_ctx4096/thinking=false. CPU 표본1개이며 SLA 아님 |
| verify-long-memory.py | PASS,5그룹. 실제 memory-worker 압축/close 중첩·4개 초과 원문 paging·중복 source 병합/민감정보 제외·학생/교사 범위·타 학생 수정404·내부 JWT 거절·최소 DB 권한·복수 출처·다른 상담 검색·수정/revision/epoch/모든 head 무효화·직접 stale FastAPI/결과 거절·추출 re-fence·직접 수정 우선·삭제 suppression/원본 보존·충돌 제외/해결·cursor 페이지·근거 없는 후보 거절·게시 rollback·close 진행 중 예약 지연·실제 extraction/source delete barrier·만료 즉시 쓰기 차단/본문 정리·탈퇴 정리 |

중간 실패는 완료로 기록하지 않았다. 테스트 async runner를 기존 asyncio.run으로 맞추고, DB 장애503 계약 및 삭제 후 정리 완료 대기를 검증에 반영했다. 충돌 게시가 epoch를 올리는 경우에도 동일 완료 요청은 추가 쓰기 없이 상태만 반환하도록 보완하고 재검증했다. 날짜 이동은 소유 UUID의 DB expires_at만 변경했으며90~365일 실제 대기 시험은 아니다. 브라우저·기존 회귀·필수 CI/병합·실제 모델 결과는 종료 후 단계 보고/PR/Jira에 추가한다.

단계별 검증을 진행한다. 아래 필수 시나리오 표는 계획이며 실제 완료 결과는 문서 하단의 단계별 기록과 CI를 따른다. 가상 데이터 fixture를 사용하고 비동기 경합은 sleep에 의존하지 않는 barrier·제어 clock·장애 hook으로 재현한다.

## 도구·계층

- Backend: JUnit, Spring Boot Test, Testcontainers(PostgreSQL+pgvector, Redis JSON/Query 지원 이미지), 실제 STOMP client. H2로 DB lock·constraint·vector 동작을 대체하지 않는다.
- AI: pytest, async 테스트, 실제 Redis Saver와 Ollama 어댑터 smoke. 단위 테스트는 결정적 fake model, 모델 품질 테스트는 고정 digest·설정·fixture를 사용한다.
- Frontend: TypeScript typecheck, 필요한 상태 로직 테스트, Playwright 핵심 사용자 여정.
- 계약/보안: OpenAPI/이벤트 schema 검증, 역할·소유권 matrix, 의존성/secret scan.
- 통합/성능: 실제 Compose 네트워크, worker/relay 강제 종료·네트워크 단절·재기동, 부하 생성 도구.

## 필수 시나리오

| ID | 시나리오 | 합격 조건 | 단계 |
| --- | --- | --- | --- |
| ENV-01 | 3서비스 build·부팅·health, Flyway 빈 DB/재실행 | 설정 재현 가능, 자동 DDL 없음, 정확 버전 기록 | 1 |
| AUTH-01 | 가입·로그인·BCrypt·바이트 제한·역할 위조 | 해시 저장, 72바이트 초과 절단 없음, 승격 거절 | 2 |
| AUTH-02 | refresh 동시 rotation/replay/만료/logout/Redis 장애 | 한 번만 소비, family 폐기, 원문 미저장, 장애 시 거절 | 2 |
| AUTH-03 | JWT alg/iss/aud/exp/키 교체·CSRF/Origin | 잘못된 token·요청 거절, 정상 흐름 유지 | 2 |
| CHAT-01 | 같은 clientMessageId 동시 저장·payload 충돌 | 원본 1건, 다른 payload 409 | 3 |
| CHAT-02 | DB rollback, relay publish 후 crash, Redis 단절 | rollback 무전달, 중복 수렴, Outbox 회복 후 전달 | 3 |
| CHAT-03 | 타 방 조회/reply/read/WS 구독·관계 해제 | 데이터 노출 없음, 기존 연결도 차단 | 3 |
| CHAT-04 | cursor 경계·오프라인·다중 탭·읽음 역전 | 누락 없이 복구, 읽음 단조, unread 정확 | 3 |
| COM-01 | presence TTL/다중 연결·알림 중복 | 정상 offline 수렴, 알림 1건, AI job 영향 없음 | 3 |
| AI-01 | 기본 한국어 상담·서버 발급 thread·타 학생 접근 | 정상 답변·이력, scope 위조 거절 | 4 |
| JOB-01 | 원본/job/outbox 트랜잭션 중 장애 | 셋 모두 저장 또는 모두 rollback | 5 |
| JOB-02 | 여러 worker 동일 thread/다른 thread | 동일 thread 유효 실행 1개·seq 순서, 다른 thread 독립 | 5 |
| JOB-03 | XREAD 후 crash, pending reclaim, stale fence | 재시도 회복, stale 결과·preview 게시 없음 | 5 |
| JOB-04 | 결과 DB 커밋 후 응답 유실·재제출 | 답변 1건·동일 hash 기존 결과·다른 hash 충돌 | 5 |
| JOB-05 | cancel/result 두 커밋 순서·queued 취소 | 먼저 커밋한 terminal 유지, 취소 이후 저장 0건 | 5 |
| JOB-06 | UI 이탈·CLOSED·DELETING 상태에서 완료 | 이탈/종료 답변 저장, 삭제 답변 거절 | 5 |
| JOB-07 | deadline·backoff·DLQ·trim·Redis 유실 | 무한 선행 대기 없음, DB reconciliation, 삭제 job 부활 없음 | 5 |
| STREAM-01 | 중복·순서 역전·reconnect·느린 구독 | preview 임시 표시, final은 DB 확정 뒤, 복구 가능 | 5 |
| MEM-01 | 완료+24h/읽기/활성 job/완료-enqueue 경합 | 읽기는 TTL 연장 없음, 활성 만료 없음, terminal 후 정확 TTL | 6 |
| MEM-02 | saver 관련 키·latest pointer·pending writes | pin/expire/delete 전 키 집합 처리 검증 | 6 |
| MEM-03 | 삭제 직후 stale saver write·Redis 복구 | 쓰기 관문 차단, head 게시 없음, 최종 잔존 없음 | 6 |
| CTX-01 | 4,000 token·최근10·초장문·tool pair·작은 num_ctx | 입력+출력+여유 한도 준수, 필요한 현재 질문 유지 | 7 |
| CTX-02 | rolling summary 오류·모순·정정·삭제 lineage | 정보 보존 fixture 충족, 삭제 내용 재등장 없음 | 7 |
| LONG-01 | 압축/close 추출 중복·통합·90~365일 | 출처/유형/만료 정확, 중복 후보 수렴 | 8 |
| LONG-02 | 추출 중 기억 수정/삭제·epoch 경합 | 명시 정정 우선, stale commit·재추출 차단 | 8 |
| LONG-03 | 세션/계정 삭제·복수 출처·기억이 든 타 세션 요약 | 잔존 근거 재평가, cache/head 무효화, 모든 파생 삭제 추적 | 8 |
| RAG-01 | 수집 중복·재임베딩·차원 변경·중간 삭제 | 모델 버전 혼합 없음, 삭제 revision 승격 금지 | 9 |
| RAG-02 | 타 학생 자료/회수된 grant/ANN ACL | 허용 자료만 검색, filtered recall 측정 | 9 |
| RAG-03 | prompt injection·가짜 인용·자료 없음 | 권한·도구 범위 유지, 유효 출처만 인용 | 9 |
| GRAPH-01 | 교과 관계·2hop/범위·학생 경유 탐색 | 제한 준수·타 학생 관찰 노출 0건 | 10 |
| GRAPH-02 | 이벤트 중복·projection 지연·Neo4j 장애·삭제 | 멱등 투영, DB deny 우선, 안전한 fallback | 10 |
| UI-01 | 학생/선생님 로그인→일반/AI 채팅→기억 수정/삭제 | 역할별 여정·키보드 접근·에러·재접속 정상 | 11 |
| SYS-01 | 서비스 재시작·백업 복원·삭제 ledger 재적용 | 새 게시 전 tombstone 복구·삭제 데이터 부활 없음 | 12 |
| SYS-02 | 전체 권한 matrix·민감 로그·dependency scan | 누출 없음, 필수 취약점 해소 | 12 |
| PERF-01 | 동시50명·초기 AI worker1·긴 대화 | PRD 후보 목표 측정, 병목/한계 보고 | 12 |

일반 채팅을 AI memory/vector/graph에 넣지 않는 테스트는 3·8·9·10단계의 공통 게이트다. 개인정보 처리 근거를 충족하지 않은 데이터로 이 테스트를 대체하지 않는다.

## 완료 판정과 증거

기능별 긍정·거절·경합·장애 테스트 중 해당되는 항목을 통과해야 한다. 실패 항목은 원인/재현 명령/수정/재실행 결과를 기록하고 완료 상태를 보류한다. 의존성 미설치·Docker 부재·권한 문제는 미실행으로 표시한다. 가상 모델 단위 통과를 실제 Ollama 통합 성공으로 표시하지 않는다.
성능 결과에는 CPU/GPU/RAM, 모델 digest/num_ctx, DB/Redis/Neo4j 버전, 동시성·샘플 수·p50/p95/오류율을 기록한다. 테스트 데이터와 로그에서 대화 전문·인증정보를 제거한다. CI 산출물과 로컬 검증 결과를 단계 보고에 연결한다.

## 설계 단계 실제 검증 기록

2026-11-27: Python 표준 라이브러리로 필수 14개 Markdown 파일과 실제 파일 수 일치, UTF-8 읽기, 비어 있지 않은 본문·제목, 코드 블록 균형, 로컬 상대 링크 대상 존재를 자동 점검했다. **PASS, exit 0**. 예기치 않은 추가 파일은 없었다. 문서 간 세션 종료/삭제·작업 상태·scope·세대/fence·memory epoch·잠금 순서와 요구사항의 단계 매핑을 교차 검토했다. 외부 URL의 장기 유효성이나 실제 의존성 설치 성공을 이 점검으로 보장하지 않는다.

최초 설계 조사 시점에는 애플리케이션 단위·통합·성능·보안 테스트가 미실행이었다. 문서 점검으로 이를 대신하지 않는다. 이후 1단계에서 실제 수행한 검증은 아래에 별도로 기록한다.

같은 날 Java 환경 후속 검증: 사용자 요청으로 Temurin JDK 21.0.13.1+2 설치 및 시스템 JAVA_HOME/PATH 설정 완료. 갱신된 환경에서 `java -version`, `javac -version`은 모두 21.0.13.1을 반환하고 실행 경로는 `C:\Program Files\Eclipse Adoptium\jdk-21\bin`이었다. 임시 디렉터리에서 `javac --release 21`로 컴파일 후 `java`로 실행해 `Runtime.version().feature() == 21` 검사를 통과(exit 0)했다. 임시 소스·class 파일은 정리했다. 당시 Docker 및 나머지 1단계는 미완료였으며 아래 검증으로 구분한다.

## 1단계 실제 검증 기록

2026-11-27, TUT-2. 검증 데이터는 환경 확인용이며 실제 학생 데이터는 사용하지 않았다.

| 검증 | 결과 |
| --- | --- |
| Docker Engine·Compose 및 hello-world | PASS, Linux 엔진·D 드라이브 가상 디스크 확인 |
| `npm --prefix frontend run build` | PASS, TypeScript 검사 및 Vite production build |
| `backend/gradlew.bat --no-daemon -p backend build` | PASS, Java21. test NO-SOURCE이므로 Java 단위 테스트 통과로 계산하지 않음 |
| `.venv/Scripts/python.exe -m pytest -q` (ai-service 디렉터리) | PASS, 2개. DB 장애에도 liveness 유지·readiness503 및 오류 정보 보호, API 문서 비공개 |
| `docker compose --env-file .env -f infra/compose.yml up -d --build --wait` | PASS, Linux 이미지3개 빌드 및 서비스7개 healthy |
| `python scripts/verify-environment.py` | PASS, 전체 서비스·비공개 포트·React/Spring/FastAPI·pgvector·Flyway·DB계정·Redis JSON/검색·Neo4j 인증 |
| Spring 재기동 후 동일 환경 검증 | PASS, Flyway 성공 이력1건 유지·재적용/중복 생성 없음 |
| 소스·구성 점검 | PASS, 생성한 비밀정보6개와 로컬 런타임 데이터가 소스에 없음. 이미지 digest8종 일치·문서 링크/인코딩 점검 |

실제 빌드 중 발견한 CSS 타입 선언·Linux module 검증 메타데이터·Starlette 테스트 의존성·Neo4j 설정 이름·Windows8080 바인딩·Redis 모듈 로딩 문제를 수정한 뒤 해당 검증을 다시 통과했다. 실패한 중간 결과를 성공으로 기록하지 않았다. 공통 환경 원격 CI는 `.github/workflows/environment.yml`에서 같은 빌드·테스트·통합 검증을 수행하며, 실제 원격 결과와 develop 병합 이력은 TUT-2 및 해당 PR의 Checks를 근거로 확인한다.

위 기록은 1단계 시점이며 이후 회원·인증 결과는 아래에 구분한다. 메시지·Agent·기억·RAG·성능·운영 보안 테스트는 후속 단계다.

## 2단계 실제 검증 기록

2026-11-27, TUT-5/TUT-29~36. 가상 회원만 사용했다.

| 검증 | 결과 |
| --- | --- |
| Java21 `backend/gradlew.bat --no-daemon -p backend build` | PASS, JUnit4개: UTF-8/최소 길이·JWT 발급/서명/iss/aud/만료/필수 claim/kid·이전 키 교체·서명 없는 JWT 거절 |
| frontend `npm --prefix frontend run build` | PASS, TypeScript·Vite build |
| `python scripts/verify-auth.py` | PASS, 실제 PG/Redis 기반 AUTH-01~03·COM-01/03. 가입/중복/역할 위조/초대 단회·만료/프로필/인가/페이지네이션/CSRF/Origin/16KB/BCrypt/탈퇴·익명화 검증 |
| Refresh 통합 경합 | PASS, barrier 동시2요청 결과200/401, family 폐기로 성공한 Access도401. HMAC digest만 저장·USED 보존·TTL 연장 없음·만료·logout·모든 세션 탈퇴 차단 |
| Redis 장애 주입 | PASS, 해당 Compose Redis 정지 시 보호/refresh/login503. finally 복구 후 정상 접근. FLUSHDB/볼륨 제거 없음 |
| Chrome headless 실제 화면 | PASS, 가입→로그인→이름 변경→새로고침 refresh→다중 탭 로그아웃→재로그인→탈퇴. HttpOnly/SameSite/path·Web Storage 비사용·JS 런타임 오류 없음 |
| 반응형 시각 검토 | PASS, 데스크톱1360px·모바일390px에서 가독성과 가로 넘침 없음 확인 |
| 기존 환경변수 보존 | PASS, 누락된 auth secret만 추가·완전한 .env 재실행 hash 동일. 숫자 포함 변수명 인식 회귀 수정 |
| 민감정보 로그 | PASS, 중복 email 오류에서 식별자가 노출되는 설정을 보완한 뒤 backend/PostgreSQL 로그에서 해당 fixture email·비밀번호·초대 코드·JWT/Refresh 원문 없음 확인 |

중간 JSX 닫는 태그·Origin 거절 오류 JSON·검증 클라이언트의 CSRF 갱신 순서 문제를 수정하고 해당 검증을 다시 통과했다. 실제 Spring/브라우저 흐름대로 변경 요청 직전 CSRF를 조회한다. JWT 키 교체는 JUnit에서 현재/이전 키 수락 및 제거 후 거절을 검증했으며 운영 배포의 실제 키 교체 실행을 의미하지 않는다.

CI 필수 `build-and-integration`은 Java/프런트/AI 테스트, Compose 기동, 환경·마이그레이션 재실행 및 인증 API/Redis 장애 테스트를 실행한다. 실제 원격 결과는 PR Checks에 연결한다. Chrome 화면 검증은 로컬 수행이며 CI에서는 아직 Playwright를 실행하지 않는다. 통합 UI 전체 E2E는11단계다. WS 토큰 회수·메시지·AI·성능/운영 보안은 후속 단계다.

## 3단계 실제 검증 기록

2026-11-30, TUT-6/TUT-37~46. 실제 PostgreSQL·Redis·WebSocket과 가상 계정/대화만 사용했다. CI·최종 develop 병합 근거는 해당 Jira와 PR Checks에 연결한다.

| 검증 | 결과 |
| --- | --- |
| Java21 Gradle build | PASS, JUnit6개(기존4개 + 메시지 정규화·바이트/제어문자·cursor 서명/방 격리2개), 실패0 |
| frontend typecheck/production build | PASS, STOMP7.5.0 lock 및 Nginx 이미지 빌드 |
| `python scripts/verify-auth.py` | PASS, 기존 전체 인증·관계·Redis 장애·로그 검사 및 인증 GET의 CSRF cookie 유지 회귀 |
| `python scripts/verify-chat.py` | PASS, 아래10개 검증 그룹. 실제 REST/Streams/STOMP 전달 |
| 방·메시지 동시성 | PASS, 동시 방 생성201/200 동일 방, 같은 키 동시 전송 원본1건, 다른 payload409, 타 방 reply404 |
| Outbox 장애 | PASS, insert 실패 시 원본·순번 rollback/무전달, XADD 거절 후 원본 유지·재시도·알림1건, XACK 거절과 backend 재시작 후 pending 멱등 복구 |
| 인가·읽음·복구 | PASS, sender 위조 거절/무시, 타인 구독·broker 목적지·잘못된 Origin/query/JWT 거절, 짧은 JWT 만료·로그아웃·탈퇴·관계 해제 연결 종료, cursor 변조/타 방 거절, 동시 읽음 단조·본인 제외 unread |
| presence·알림·AI 경계 | PASS, 다중 연결/만료/담당 범위·알림 소유권·중복 방지, chat 전용 이벤트 및 AI DB 계정의 메시지 SELECT 거절, 테스트 식별자·본문·비밀번호·JWT 로그 미노출 |
| Chrome headless 두 사용자 | PASS, 로그인→방 생성→실시간 양방향 대화→답변/읽음→새로고침→오프라인 누락 복구→프로필 변경, JS 런타임 오류0·Web Storage 미사용 |
| 반응형 시각 검토 | PASS, 데스크톱1440px·모바일390px, 상단 버튼 줄바꿈·가로 넘침 없음·복구 후 오류 문구 해제 |
| `python scripts/verify-environment.py` | PASS, 7서비스 healthy·비공개 포트·React/Spring/FastAPI·pgvector·DB 역할·Redis JSON/Query·Neo4j, Spring 재시작 후 Flyway1/2/3 각1건 유지 |

10개 채팅 그룹은 방/참여자, 커밋 후 전달, 멱등/답변, 인증 STOMP SEND, 구독/handshake 거절, cursor/읽음, DB rollback, XADD 장애, XACK/restart, presence/회수/AI·로그 경계다. fixture 정리는 해당 UUID에 한정하고 ACL은 finally 원복했다.

중간 검증에서 발견한 simple broker 구독 receipt 부재, 인증 GET의 CSRF cookie 삭제 경합, 오프라인 연결 갱신 예외, 모바일 버튼 넘침·복구 후 잔여 오류를 보완하고 해당 실제 프로토콜/인증/브라우저 테스트를 다시 통과했다. CSRF와 Origin 검증은 유지했다. 첫 Linux 의존성 다운로드 실패는 refresh-dependencies와 BuildKit Gradle cache로 복구했고 lock/SHA 검증을 해제하지 않았다.

브라우저 검증은 로컬에서 수행했으며 필수 CI에는 재현 가능한 Java·frontend·Python·환경·인증·채팅 스크립트를 실행한다. 50명 부하·다중 Spring replica·운영 보관/백업·전체 접근성은 미실행이며 완료로 계산하지 않는다. AI Agent·기억/RAG는 이번 단계의 구현·검증 대상이 아니다.

## 4단계 실제 검증 기록

2026-11-30, TUT-7/TUT-47~52. [AI_BASIC_DESIGN](AI_BASIC_DESIGN.md) 및 [PHASE_04_REPORT](PHASE_04_REPORT.md)의 범위로 수행했다. 필수 원격 CI·최종 merge 근거는 해당 PR/Jira에 별도 연결한다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 Gradle build/JUnit | PASS,7개 실패0. AI 질문/답변 UTF-8 한도·정규화·제어문자 정책1개 추가 |
| Python pytest | PASS,13개. 내부 JWT aud/sub/scope/hash/만료·수명 한도·미인증 거절, schema/16KB/오류 비노출, LangGraph 한국어 응답, 모델 오류·timeout·빈 출력, 생성1개·정리·digest 불일치 |
| Frontend·Docker build | PASS, TypeScript/Vite 및 Spring/FastAPI/Nginx Linux 이미지, dependency lock/SHA 유지 |
| `python scripts/verify-ai.py` | PASS, 실제 DB/서비스와 가상 Ollama 프로토콜 연결. 아래9그룹 |
| AI 통합9그룹 | 학생/타 학생/교사·thread 범위, 질문/turn/요청 Outbox rollback, 완료 원본/Outbox/멱등·cursor, 모델 오류/빈 출력/timeout, 같은 thread 중복·CLOSED 진행 중 수락, 서비스 복구 후 같은 키 재시도, lease 만료/새 fence의 stale 응답 거절, 탈퇴 후 저장 거절·로그, AI DB 계정의 원본 SELECT 거절·일반 chat Outbox 분리 |
| `python scripts/verify-ai.py --live` | PASS, 실제 gemma4:e2b digest 일치·CPU·context4096, 한국어 통분/덧셈/최종3/4. 최종 REST11.203초·답변288바이트, Ollama 적재 보고1,083,032,206바이트·VRAM0. 표본1개이며 p95/peak RSS/학습효과 검증 아님 |
| 기존 회귀 | PASS, verify-environment·verify-auth·verify-chat 순차 실행.7서비스/비공개 포트·pgvector/DB역할/Redis/Neo4j·재시작 Flyway1~4 각1건, 인증·CSRF/Refresh·Redis 장애·일반 채팅10그룹 |
| Chrome 실제 AI UI | PASS, 학생 새 상담·실제 답변, 교사 화면 제외,503 재현 후 같은 clientMessageId 재시도, 새로고침 이력·상담 종료, JS 오류0·Web Storage 미사용 |
| 시각·민감정보 | PASS,1440px/390px·가로 넘침 없음·수식 텍스트·모바일 제목/버튼 간격. 소스142파일에서 비밀정보9개 원문 미포함, Markdown23개 UTF-8/상대 링크/코드블록·diff check. fixture 자격정보 제거 |

초기 실제 모델의 힌트만 반환하는 답변은 최종 결과 기준 불충족으로 기록하고 질문/튜터 안내를 보완해 다시 통과했다. LaTeX 원문 표시·모바일 버튼 간격은 텍스트 지침/CSS로 보완 후 브라우저를 재검증했다. 컨테이너 교체 중 초기 검증의502/JSON 파싱 오류는 기동 완료 순서를 확인하고 Nginx DNS 재조회로 보완했다. 로컬 pytest cache 경로 권한 경고는 `-p no:cacheprovider`로 실행하여 실제13개 테스트를 경고 없이 통과했다.

가상 Ollama는 CI 재현용이며 실제 모델 평가를 대체하지 않는다. 브라우저와 실제 모델은 로컬 검증이다. 비동기 worker·취소/삭제·preview/final·자동 재개·기억/RAG·운영 보관/백업·50명 부하는 미실행이며 후속 단계다. AI Outbox는4단계에서 DB에만 기록하고 커밋 후 REST 이력을 제공한다.

## 5단계 실제 검증 기록

2026-12-02, TUT-8/TUT-53~62. [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)과 [PHASE_05_REPORT](PHASE_05_REPORT.md)의 범위다. 원격 필수 CI·최종 develop 병합 근거는 PR/Jira에 연결한다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 Gradle build/JUnit | PASS,8개 실패0. 임시 preview의 MessagingException 격리와 영구 final 전송 실패 보존을 추가 검증 |
| Python pytest·잠금 | PASS,16개. 기존13개와 실제 LangGraph 토큰 stream, UTF-8 batching·동일 결과 재전송, 거절 preview 이후 무저장. 해시 lock의60개 설치 패키지 정합성 확인 |
| Frontend·Linux 이미지 | PASS, TypeScript/Vite 및 backend·ai-service/worker·frontend 빌드. lock/SHA 검증 유지 |
| 비동기 통합 | PASS, 실제 PG/Redis/REST/STOMP와 가상 Ollama에서 verify-ai-async.py의 아래9그룹 검증. 호환 verify-ai.py도 같은 스크립트 실행 |
| 원자성·권한 | PASS, 학생/교사/타 학생/thread·worker JWT aud/scope/hash/만료·외부 토큰 거절, 같은 키 동시 등록·다른 payload409·Outbox 실패 rollback |
| 직렬화·결과 | PASS, 같은 thread 두 worker 경합·다른 thread 독립, heartbeat/fence·preview 중복/간격·완료 전 원본 무저장·final/결과 hash 멱등. V4의 job 없는 원본 문답 쌍도 입력 이력으로 연결 |
| 취소·종료·삭제 | PASS, cancel/result 두 순서와 barrier 경합의 terminal/답변 수, CLOSED 진행 중 저장, 세대/tombstone·즉시404·늦은 응답 거절/cleanup |
| 복구·장애 | PASS, lease 만료/새 attempt·fence·backoff/3회·5분 deadline/DLQ, XADD 장애/entry 유실 재게시, 실제 worker stream·같은 thread 대기, 취소 후 무저장·SIGKILL/PEL 회수, XACK 장애/재시작 뒤 답변1건·pending 해소 |
| 로그·분리 | PASS, 탈퇴 후 원본 정리, 실제 worker/AI DB 권한 분리, fixture 식별자·비밀번호·Access/worker JWT와 본문 로그 미노출 |
| 실제 Ollama | PASS, --live에서 gemma4:e2b 고정 digest·context4096·한국어 분수 풀이와3/4·원본 저장. enqueue부터 관측52.422초, attempt1, 답변398바이트. CPU 표본1개로 p95/SLA/학습효과 검증 아님 |
| Chrome UI·시각 | PASS, 학생/교사 별도 컨텍스트, preview→취소/제거·503 후 같은 키 재시도·final1건·새로고침/연결 복구·CLOSED 저장·삭제 확인/정리·교사 AI 제외·JS 오류0·Web Storage 비사용.1440/390px 시각 확인 |
| 기존 회귀 | PASS, verify-environment/auth/chat.8서비스 healthy/비공개 포트·DB 역할/pgvector/Redis/Neo4j, 재시작 Flyway1~5 각1건, 인증·CSRF/Refresh·Redis 장애·일반 채팅10그룹 |
| 소스·문서 점검 | PASS, 소스158파일에 로컬 비밀정보10개 원문 없음. Markdown25개 UTF-8·상대 링크·코드블록, diff check·가상 브라우저 자격정보 제거 확인 |

9개 비동기 출력 그룹은 권한/원자성, 직렬화/preview/final, 취소/종료/삭제, lease/retry/DLQ, XADD/재게시, worker stream/CLOSED, 취소/SIGKILL/PEL, XACK/restart, 탈퇴/로그/DB 권한이다. 소유 fixture UUID만 정리하고 ACL·가상 모델 override·worker 설정은 finally 원복했다. 볼륨 삭제·FLUSH·전체 stream 삭제는 수행하지 않았다.

중간 LangGraph 콜백 누락은 RunnableConfig 전달로 수정했고 저장소 프록시의 필드 직접 접근은 Repository 메서드로 옮겼다. 기동/장애 검증 순서를 직렬화하고 공백 preview 조각, UI 재시도/terminal 정리·삭제 확인 표시를 보완한 후 해당 검증을 다시 통과했다. uv 캐시 접근 거절은 승인된 실행에서 pip check를 다시 수행해60개 호환을 확인했다. 실패·미실행을 통과로 계산하지 않았다.

실제 모델·Chrome 검증은 로컬이며 CI는 가상 모델과 실제 서비스 통합을 실행한다. worker1/Spring1의 기능 검증이다. 다중 Spring fanout·부하/50명·운영 TLS/키 교체/백업·전체 접근성·기억/Checkpointer/RAG는 이번 완료 범위가 아니다.

## 6단계 실제 검증 기록

2026-12-02, TUT-9/TUT-63~67. [SHORT_MEMORY_DESIGN](SHORT_MEMORY_DESIGN.md)과 [PHASE_06_REPORT](PHASE_06_REPORT.md)의 범위다. 실제 원격 필수 CI와 최종 병합은 PR/Jira에 연결한 뒤 완료 처리한다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 Gradle build/JUnit | PASS,8개 실패0 |
| Python pytest·해시 lock | PASS,20개. UTF-8/600바이트/완전한 문답 쌍3개·체크포인트 거절 시 결과 미제출1개 추가, 설치67개 호환 |
| verify-memory.py | PASS, 실제 PG/Redis/Saver8그룹. JSON checkpoint·pending-write·latest·registry4유형, 후보 비공개/다른 hash409·승인 head 원자 승격 |
| 재시작·수명 | PASS, 프로세스 재시작 후 승인 state 복구, terminal+24h/23h 시각 이동, Saver 실제 읽기와 UI 조회의 TTL 비연장, enqueue/이전 terminal barrier 후 sweep이 active pin 유지, 만료 후 빈 문맥 |
| 취소·삭제·권한 | PASS, 이전 정상 head 유지·취소 후보 폐기, 세션 삭제/탈퇴·직접 FastAPI stale guard409·새 attempt/fence·save/delete barrier·전체 key 정리, 학생 범위·원본/업무 직접 권한 없음·PUBLIC 함수 EXECUTE 없음 |
| Redis 장애/복원 | PASS, 중지 시 새 enqueue503·DB 삭제 유지, 복구 후 key 삭제와 별도 ai_checkpoint_cleanup DONE, 최초 DB 기반 sweep 후 준비 |
| 기존 AI 회귀 | PASS, verify-ai.py9그룹. 질문/job/Outbox rollback·중복·직렬화·취소/삭제·preview/final·XADD/큐 유실·SIGKILL/PEL·XACK/restart·로그/DB 권한 |
| 실제 Ollama | PASS, 고정 gemma4:e2b/num_ctx4096·한국어 분수 풀이3/4·답변398바이트·승인 head 저장,75.25초/attempt1. CPU 표본1개이며 SLA/p95/학습효과 검증 아님 |
| 환경·소스 | PASS,8서비스 healthy/비공개 포트·DB 역할/pgvector·독립 Redis JSON/Query·Neo4j·Spring 재시작 Flyway1~7 각1건. 소스167파일에서 로컬 비밀정보10개 원문 없음, Markdown27개 UTF-8/상대 링크/코드블록·diff check·가상 브라우저 자격정보 제거 |

시간 검증은 소유 UUID의 DB 완료/만료 시각만 이동했고24시간을 실제 대기한 부하 시험은 아니다. token 생성 중간 복구 대신 승인된 대화 state를 새 attempt에서 사용한다. 초기 state는 기존 최대2문답/600 UTF-8바이트이며7단계 요약·최근10개·압축/RAG를 완료한 것으로 해석하지 않는다.

중간 실패는 통과로 세지 않았다. SQLAlchemy asyncio greenlet 누락, subgraph 예약 namespace 사용, 내부 HTTP 프로토콜과 checkpoint Redis 연결 대기 문제를 수정하고 실제 재시작·장애 경로를 재실행했다. 이미 적용한 V6을 수정하지 않고 별도 Redis 정리 ledger를 V7로 추가했다. 전체 백업/재해 복구·운영 부하/다중 Spring·키 교체는 후속 검증이다. 원격 필수 CI는 기존 frontend/인증/일반 채팅과 본 기억 검증을 함께 수행한다.

## 7단계 실제 검증 기록

2026-12-02, TUT-10/TUT-68~72. [CONTEXT_IMPLEMENTATION](CONTEXT_IMPLEMENTATION.md)과 [PHASE_07_REPORT](PHASE_07_REPORT.md)의 범위다. 원격 필수 CI·최종 병합 근거는 PR/Jira에 연결한 뒤 완료 처리한다.

| 검증 | 실제 결과 |
| --- | --- |
| Java21 Gradle build/JUnit | PASS,9개 실패0.1,600 UTF-8바이트/한글 경계·명시 정정 접두사 검증 |
| Python pytest | PASS,38개. 기존20개+보수 추정/한국어·이모지·작은 profile/4,000 기준·출력/thinking/여유·10개/완전한 쌍·출처/revision/목표/정정/미해결·AI 추론 우선 차단·summary 실패·usage 초과·비절단 요청·미지원 tool 거절 |
| verify-context.py | PASS, 실제5그룹. 후보 비공개/Outbox 실패 rollback·이벤트/예약 멱등·최근 window와 목표/미해결 요약·정정/reset/학생 범위/원본 보존·result/reset barrier·직접 stale writer·삭제/긴 인용 fallback·actual worker usage overrun |
| 정정 실패/취소 | PASS, 접수 시 세대/head/예약 무효화, 정정 답변을 취소한 뒤 새 질문에서도 이전 history/summary 빈 상태 유지 |
| 기존 회귀 | PASS, verify-ai.py9그룹 및 verify-memory.py8그룹. 저장/취소/삭제·XADD/PEL/SIGKILL/XACK·로그·TTL/active pin·재시작/Redis 장애·최소 DB 권한 |
| 실제 Ollama | PASS, gemma4:e2b 고정 digest·context_length 확인·실제 num_ctx4096/생성256/thinking=false. 한국어 분수 풀이3/4·334바이트/승인 head 저장.41.5초/attempt1, 실제 prompt153/출력132·추정697≤입력 budget2560. CPU 표본1개이며 p95/SLA/학습효과 검증 아님 |
| 환경 | PASS,8서비스 healthy/비공개 포트·DB 역할/pgvector·Redis JSON/Query·Neo4j·Spring 재시작 Flyway1~8 각1건 |
| 소스·문서 | PASS,176소스파일에 실제 비밀정보10개 원문 없음·Markdown29개 UTF-8/코드블록/상대 링크·diff check·가상 브라우저 자격정보 제거 |

검증은 소유 UUID의 trigger/작업/상태와 private 프로토콜 fixture만 사용하고 finally에서 모델/worker/AI 서비스·소유 key·가상 계정을 정리한다. 볼륨 삭제·전체 Redis 초기화는 수행하지 않았다. 공급자 usage 초과 조각은 임시 preview로 끝나며 원본/승인 head에 저장되지 않는다.

요약은 추출형/원문 인용이며 semantic 재작성·장기 기억 추출 완료가 아니다. 예약은 RESERVED 상태이고 원본 source 검증/유형별 보관·epoch/suppression은8단계다. RAG/도구의 실제 budget 통합·신규 모델/운영 부하/다중 Spring·전체 백업 복구는 후속 검증이다. CI는 기존 frontend·인증/일반 채팅과 본 context 검증을 모두 실행한다.
