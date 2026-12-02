# 5단계 AI 비동기 응답 결과

기준일2026-12-02(Asia/Seoul). [TUT-8](https://gad03302.atlassian.net/browse/TUT-8), WBS05.01~05.10/TUT-53~62. 브랜치 `feature/TUT-53-ai-async-jobs`, PR base develop. Java21을 유지한다. 원격 필수 CI·최종 병합 근거는 Jira/PR에 연결하며 그 전에는 완료 처리하지 않는다. 기억/Checkpointer·Context Engineering·RAG는 이번 범위가 아니다.

## 구현 결과

- 동기 turns 검증 경로를410으로 종료하고 messages202와 jobs 조회/취소를 제공한다. 질문·turn/job·요청 Outbox를 한 트랜잭션에 등록하고 같은 키/내용은 기존 작업을 반환한다.
- 세션의 순번·active job·generation·단조 fence와60초 lease,10초 heartbeat,3회/5분 한도·backoff를 구현한다. 별도 worker UUID/attempt/fence/세대/활성 계정과 실제 DB 시각을 claim/heartbeat/result/preview에서 검증한다. 동일 thread는 선행 작업 종료 전 claim을 거절하며 다른 thread는 독립적이다.
- Redis Streams의 ID 이벤트와 별도 Python worker를 추가했다. XAUTOCLAIM pending 회수, 결과 수락/terminal 확인 후 ACK/개별 삭제, DB Outbox 재게시·stale lease·deadline reconciliation과 durable DLQ/운영 metrics를 제공한다. worker에는 DB 비밀번호를 주지 않는다.
- 결과 hash/assistant UNIQUE·terminal/최종 Outbox를 원자 저장한다. 같은 수락 결과의 재제출은 기존 성공, 다른 결과/폐기 attempt는409다. 결과·취소·삭제가 같은 사용자→session→job 잠금 순서를 사용한다.
- close는 기존 작업을 저장하고 delete는 세대 증가·tombstone·취소·cleanup으로 즉시 조회/게시를 차단한다. 원본 본문과 제목/hash를 정리하고 terminal ID와 tombstone은 부활 방지용으로 유지한다. 탈퇴 계정도 같은 경로로 정리한다.
- LangGraph message stream을 최대256 UTF-8바이트 preview로 전송하고 DB에는 seq만 기록한다. 본문은 영구 저장하지 않으며 outbound에서도 현재 권한을 재검사한다. final은 커밋한 Outbox ID를 사용한다. UI는 작업 상태·임시 미리보기·취소·같은 등록 키 재시도·종료/삭제 확인과 DB 재접속 복구를 제공한다.

## 변경 파일

| 영역 | 주요 경로 |
| --- | --- |
| Backend | aichat/entity/AiJob, dto/JobDtos, repository/AiJobRepository, service/AiJobsService·AiJobPump·AiJobEvents, security/WorkerSecurity, web/AiJobsController |
| 기존 경계 | AiService·AiRepository의 원본/세션 접근 및 동기 경로 종료, SocketConfig의 AI outbound 범위 검사 |
| DB | backend/src/main/resources/db/migration/V5__ai_async_jobs.sql: jobs·세대·Outbox 상태·tombstone/cleanup·dead-letter |
| Python | ai-service/app/worker.py, tutor.py·main.py의 모델 설정/stream config, Redis7.4.1과 prod/dev 해시 lock |
| UI | frontend/src/AiPanel.tsx·ChatPanel.tsx·api.ts·style.css: 상태/preview·원본/취소·삭제·재접속 |
| 실행/검증 | infra/compose.yml의8번째 worker, 환경 초기화/예제, verify-ai-async.py·호환 verify-ai.py, streaming Ollama fixture, 환경5 migration 검사, Python worker 테스트·CI |
| 문서 | AGENTS·README·AI_ASYNC_DESIGN·API_SPEC·DATABASE·AI_AGENT/BASIC_DESIGN·ARCHITECTURE·SECURITY·LOCAL_SETUP·TASKS·TEST_PLAN 및 본 보고 |

## 실제 검증

Java21 Gradle build/JUnit8개, Python16개, frontend typecheck/Vite와 Linux 이미지 빌드가 통과했다. 임시 preview 전송 실패의 격리와 영구 final 전송 실패의 Outbox 재시도 경계도 검증했다. Python은 실제 LangGraph 토큰 조각·UTF-8 preview batching·동일 결과 재전송·거절 preview 이후 무저장을 기존13개와 함께 검증했다. 해시 lock의60개 Python 패키지 정합성도 확인했다.

`verify-ai-async.py`의 실제 PG/Redis/REST/STOMP와 가상 Ollama 통합을 통과했다. 원자 rollback, 같은 키 경합, 별도 worker의 동일 thread 거절/다른 thread 독립, preview/final·결과 hash/중복, 결과/취소 두 순서와 barrier 동시 경합, close·delete/계정 탈퇴·cleanup, stale lease/fence·backoff/한도/deadline/DLQ, XADD 장애/큐 entry 유실 재게시, worker SIGKILL/PEL 회수, XACK 장애 후 재시작과 답변1건, 로그·원본 DB 권한을 확인했다. 4단계 원본도 문답 쌍으로 보존·문맥 연결하는 전환 회귀를 추가했다. 최종 실행 결과는 TEST_PLAN/Jira의 최신 기록을 따른다.

`--live`는 실제 설치된 gemma4:e2b/Ollama를 별도 worker에서 실행하고 한국어 분수 풀이와3/4 정답·DB 저장을 확인했다. 단일 개발 PC 표본의 enqueue부터 완료 관측까지52.422초, attempt1·답변398바이트였다. 모델 digest/num_ctx4096 등 기존 고정 설정을 유지한다. CPU 환경의 표본1개이므로 p95/동시50명/SLA·학습효과 검증이 아니다. CI 가상 모델로 이 실제 결과를 대체하지 않았다.

Chrome의 학생·교사 별도 컨텍스트에서 임시 preview→취소/제거,503 등록 실패 뒤 같은 키 재시도, final 원본1건, 새로고침·연결 이탈/복귀, CLOSED 진행 중 저장, 삭제 확인/화면 정리, 교사 AI 제외·JS 오류0·Web Storage 비사용·1440/390px를 통과했다. 가상 worker 설정·소유 fixture 계정/자격정보는 원복·정리했다. 환경·인증·일반 채팅 회귀도 통과했으며8서비스·비공개 포트·PG/Redis/Neo4j·Flyway1~5 각1건 재기동과 기존 경합·장애를 확인했다.

중간 실패는 완료로 세지 않았다. LangGraph 콜백 누락을 RunnableConfig 전달로 수정했고, 저장소 프록시의 필드 직접 접근 오류를 Repository 메서드로 옮겼다. 기동과 테스트를 동시에 실행하지 않도록 순서를 맞췄으며 preview 공백 조각·재시도/terminal 정리·삭제 확인 영역을 보완하고 해당 검증을 재실행했다.

## 제약과 다음 작업

초기 worker1·Spring1/simple broker다. 다중 Spring fanout, 부하/모델 성능·운영 TLS/키 교체·백업/물리 보관 정책·전체 UI 접근성은12단계까지 추가 검증한다. DLQ 자동 재실행과 preview 전체 재생은 제공하지 않는다. 삭제 후 원본은 정리하되 최소 UUID/tombstone/terminal 메타데이터는 남으며 백업 삭제 완료를 의미하지 않는다. 실제 사용자 대화는 검증에 사용하지 않았다.

다음은 사용자 확인 후6단계 AI 단기 기억이다. Redis Checkpointer의 실행 namespace/accepted head,24시간 TTL·활성 pin·cleanup과 오래된 writer/삭제 후 재생성 방지를 구현한다. 현재는 원본의 제한된 문답 쌍만 입력하며 단기/장기 기억·RAG 완료로 해석하지 않는다.
