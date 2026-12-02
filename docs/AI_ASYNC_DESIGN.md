# 5단계 비동기 AI 구현 계약

2026-12-02, TUT-8/TUT-53~62. Java21, 기존 회원·일반 채팅 및 V4 원본을 보존한다. 기억/Checkpointer/RAG는 추가하지 않는다. 4단계 동기 turns는410으로 종료하고 신규 질문은 POST /ai/sessions/{id}/messages →202 {jobId,messageId,status}로 등록한다.

## DB 권위와 상태

V5는 세션 generation·next_job_seq·active_job과 ai_jobs를 추가한다. V4 turn과 job은 같은 UUID로 연결하며 기존 완료 원본은 그대로 조회한다. 등록은 사용자→세션 잠금 아래 질문/turn/job/요청 Outbox를 원자 커밋한다. clientMessageId+canonical hash UNIQUE로 중복을 수렴하고 다른 내용은409다. OPEN만 신규 입력을 받고 CLOSED는 진행 중/대기 작업을 유지한다.

QUEUED→RUNNING→SUCCEEDED 또는 RETRY_WAIT→RUNNING, 한도·deadline 초과는 FAILED, 취소는 CANCELLED다. terminal은 불변이다. session의 가장 작은 미종료 job seq만 claim한다. claim마다 attempt/fence를 증가시키고 worker UUID·60초 lease를 DB에 기록한다. heartbeat10초, 최대3회·등록 후5분 deadline,2^attempt초(최대30)+jitter backoff를 초기값으로 사용한다. 결과·heartbeat·preview는 같은 사용자→session→job 잠금 순서에서 활성 계정·세대·RUNNING·worker/attempt/fence·실제 DB clock의 유효 lease를 검사한다. 모델 호출 중 DB 잠금을 유지하지 않는다.

결과는 canonical answer SHA256을 확인하고 assistant UNIQUE(turn,role), resultHash·SUCCEEDED·완료 Outbox를 함께 저장한다. 같은 수락 attempt/hash 재제출은 기존 성공, 다른 hash는409다. 취소/삭제와 결과는 동일 잠금 순서로 먼저 커밋한 상태가 승리한다. 성공 이후 취소는 성공 상태를 반환한다.

## 큐·복구·전달

Spring relay가 요청 Outbox를 tutor:ai:jobs에 {eventId,jobId,schemaVersion}으로 발행한다. Python 별도 ai-worker 컨테이너는 DB 권한 없이 worker JWT로 claim/heartbeat/preview/result/failure를 호출한다. 임의 consumer UUID와 XAUTOCLAIM(60초 idle)로 pending을 회수한다. terminal 또는 결과 DB 수락을 확인한 뒤 XACK/XDEL하며 미확정 항목을 MAXLEN으로 지우지 않는다. 선행 작업 때문에409면 pending을 유지하고 다음 항목/다른 thread를 확인한다. 초기 worker1·Spring1 replica이며 DB 직렬화는 replica 수와 무관하게 검증한다.

DB reconciler는 유실 큐를 Outbox 재게시, stale lease를 RETRY_WAIT/FAILED, deadline 초과를 FAILED로 전환한다. FAILED는 DB dead-letter에 기록하고 ID만 Redis DLQ에 발행한다. 재게시·DLQ 전달은 at-least-once다. 자동 무한 재시도나 취소/삭제 job 부활을 허용하지 않는다. 내부 metrics는 상태·pending Outbox·stale lease·cleanup 수를 제공한다.

완료/실패/취소 상태는 커밋한 Outbox만 user queue로 전송한다. preview는 최대256바이트 delta·attempt/fence/generation/seq와 provisional=true를 가지며 본문을 DB/Redis에 저장하지 않는다. DB에는 preview_seq만 단조 기록하고 커밋 후 WS로 보낸다. outbound에서도 현재 job/session을 재검사해 취소/삭제 이후 대기 중 preview를 버린다. 클라이언트는 attempt·seq로 중복 제거하고 terminal에서 preview를 폐기하며 DB job/메시지로 복구한다. preview 전체 재생은 보장하지 않는다.

## 삭제·보안·경계

DELETE session은 generation/fence 증가·DELETING·모든 비종료 job 취소·tombstone·cleanup ledger를 원자 기록한다. 이 시점부터 조회/claim/결과/preview를 거절한다. cleanup은 같은 잠금 순서로 원본 메시지를 지우고 제목/요청 hash/결과 hash를 정리한 뒤 DELETED와 ledger DONE을 기록한다. UUID·terminal 상태·tombstone은 재시도 방지용으로 보존한다. 실제 백업/운영 보관 만료는12단계다. 아직 기억이 없으므로 파생 기억 정리 완료를 주장하지 않으며6단계 writer도 이 세대를 검사해야 한다. 탈퇴 계정은 즉시 결과 거절하고 reconciler가 같은 삭제 경로로 정리한다.

worker 인증은 별도 AI_WORKER_JWT_KEY의 HS256, iss=tutor-worker/aud=tutor-spring/sub=ai-worker/scope=ai:worker, 최대30초·jti/iat/nbf/exp·bodyHash를 검증한다. 외부 Access·FastAPI 서비스 JWT는 수락하지 않는다. 내부 경로만 별도 stateless 체인을 사용하며 외부 CSRF/Origin 검증은 유지한다. 프레임/HTTP 크기를 제한하고 raw token·대화·오류 상세는 로그에 남기지 않는다. 일반 채팅은 AI 입력에서 제외한다.

## 완료 게이트

실제 PG/Redis/WS로 원자 rollback·같은 키 경합·2 worker claim·thread 순서/독립성·lease/fence·결과 멱등·취소 두 순서·close/delete/탈퇴·worker crash/PEL·큐 유실·XADD/XACK 장애·backoff/한도/deadline/DLQ·preview/final·재접속·로그 범위를 검증한다. CI 가상 모델과 로컬 실제 Ollama/브라우저를 구분한다. 기존 인증·채팅 회귀, 필수 CI·develop 병합 전 완료 처리하지 않는다.

근거: [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/), [XACK](https://redis.io/docs/latest/commands/xack/), [LangGraph streaming](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/streaming.mdx).
