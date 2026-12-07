# 시스템 아키텍처

Python AI의 [MVC 역할 분리](AI_MVC_REFACTOR.md)는 main을 조립 지점으로 줄이고 Router→Service→Repository·Schema 경계를 명시한다. 외부 API/화면은 기존 Spring/React를 유지한다. 기억의 단일 PG connection/행 잠금과 Neo4j 투영 트랜잭션은 이동 전과 같은 경계를 유지한다.

사용자 요청에 따른 [MVC 1차 개선](MVC_REFACTOR.md)은 React View·Spring MVC Controller와 Model(Service/Entity/Repository)을 유지하면서 응답 DTO/의존성을 정리한다. 전송 계약은 dto 패키지에 정의하고 Controller가 Service 내부 응답 타입/DB 행을 외부 계약으로 노출하지 않게 한다. 상세 범위와 기존 API·보안/일관성 불변조건은 위 계약을 따른다.

11단계 learning overview는 Spring의 읽기 집계 Repository/Service/Controller로 분리한다. 기존 PG 원본/graph provenance 검사를 재사용하며 Neo4j/모델 호출·새 DDL/파생 기억은 없다. React 메뉴는 ChatPanel의 WS/AI 이벤트 연결을 유지하고 숨겨진 일반 대화의 읽음·스크롤을 차단한다. 학습 분석은 별도 학생 컴포넌트로 관리하고 요청 세대/오류 시 데이터 비움으로 늦은 응답을 차단한다.

10단계는 Spring graphScheduler→내부 FastAPI 고정 Neo4j adapter를 추가한다. PostgreSQL의 trigger/outbox·scope version/token·원본 ACL이 권위이며 Neo4j는 다시 만들 수 있는 metadata 투영이다. 검색 HTTP 중 PG 잠금을 유지하지 않고 결과 소비 시 현재 원본을 재검증한다. 외부 진입점/서비스 수는 유지하며 그래프 장애는 Vector 검색으로 복구한다. 상세 [GraphRAG 계약](GRAPH_RAG_IMPLEMENTATION.md).

로컬9단계 자원 정책은 공유 Linux flock으로 ai-service 임베딩과 ai-worker 생성 호출을 직렬화하고 전후 모델을 메모리에서 내린다. 기존9개 서비스에 model-lock-data 메타데이터 볼륨을 추가하며 사용자 본문/비밀정보는 저장하지 않는다. 업무 상태·동일 thread 직렬화·삭제 일관성의 권위는 여전히 PostgreSQL seq/lease/fence/epoch다. 이 파일 잠금은 단일 Compose 호스트에만 적용되며 분산 모델 스케줄러를 구현한 것으로 해석하지 않는다.

9단계는9개 Compose 서비스를 유지한다. React 자료 관리→Spring 권한/DB durable 수집 상태→전용 ragScheduler→내부 FastAPI 격리 parse/bge-m3 embed→Spring revision/fence 조건부 청크/READY 게시다. AI 검색은 질문 임베딩 후 PG ACL/exact cosine, job refs와 FastAPI checkpoint/최종 저장 관문을 연결한다. 모델·파서 HTTP 동안 DB 잠금을 유지하지 않는다. 자료 변경은 advisory mutation lock→영향 사용자/control UUID순→문서→session/job 순서이며 기존 단일 학생 기억/AI 잠금과 충돌하지 않게 한다. [VECTOR_RAG_IMPLEMENTATION](VECTOR_RAG_IMPLEMENTATION.md)을 따른다.

8단계부터 Compose는9개 서비스다. 별도 memory-worker/LangGraph → Spring 전용 내부 JWT → PostgreSQL 예약 claim/staging/원자 게시 경로를 추가한다. 이 worker에는 DB/Redis/Ollama 자격을 주지 않는다. 외부 기억 CRUD/검색·revision/수명은 Spring이 소유한다. 공통 잠금 순서는 사용자→학생 memory control→session→job/추출 예약이다. FastAPI checkpoint와 결과 저장도 학생 epoch/참조 기억을 검증한다. 학생 변경은 모든 head/요약을 무효화한다. 상세는 [LONG_MEMORY_DESIGN](LONG_MEMORY_DESIGN.md), 과거 단계 절은 당시 구현 기록이다.

6단계 기억 경로는 worker → Spring 내부 worker 인증/실행 검사 → FastAPI memory adapter → 제한 DB 함수의 동일 행 잠금 → 전용 checkpoint-redis AsyncRedisSaver다. worker는 DB/체크포인트 자격을 받지 않는다. Spring 결과 트랜잭션이 승인 head를 소유하고 FastAPI 정리기가 같은 DB lifecycle 잠금 아래 pin/절대 만료/삭제를 적용한다. 상세 계약은 [SHORT_MEMORY_DESIGN](SHORT_MEMORY_DESIGN.md)을 따른다.

상태: 검토용 초안. 초기 배포는 모듈형 Spring Boot 애플리케이션, 내부 FastAPI, 별도 Python worker를 사용한다.

현재5단계는 [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)의 비동기 경로다. React→Spring202 등록→PostgreSQL Outbox→Redis Streams→별도 Python ai-worker/LangGraph/ChatOllama→Spring 조건부 저장→최종 Outbox/STOMP로 연결한다. 초기 worker1·Spring1 replica,8개 Compose 서비스다. worker는 DB 자격정보 없이 별도 JWT로 실행 권한/입력/heartbeat를 받고 임시 조각만 preview로 전송한다. 취소·삭제·세대/lease/fence와 결과 저장은 Spring/PostgreSQL의 권위다. 체크포인트·기억/RAG는6단계 이후이며 아래 전체 목표 구조와 현재 완료 범위를 구분한다.

```mermaid
flowchart LR
  U[React / TypeScript] -->|REST / STOMP TLS| B[Spring Boot]
  B --> P[(PostgreSQL + pgvector)]
  B --> R[(Redis 인증 / presence / Streams)]
  O[DB Outbox relay] --> R
  P --> O
  R --> W[Python AI worker / LangGraph]
  W -->|claim / heartbeat / result| B
  B -->|내부 제어 / 조회| F[FastAPI]
  W --> C[(Redis Checkpointer)]
  W -->|범위 제한 검색| P
  W --> N[(Neo4j)]
  W --> L[Ollama]
```

## 책임 및 배포 경계

| 구성요소 | 책임 | 금지 |
| --- | --- | --- |
| frontend | 역할별 UI, cursor 동기화, 임시 스트리밍 표시 | DB·FastAPI 직접 접근 |
| Spring common/identity | 인증, 담당 관계, 알림, 오류 계약 | 학생 역할 자기 승격 |
| Spring chat | 일반 방·원본·읽음·인가 | 일반 대화 AI 자동 수집 |
| Spring aichat | 세션·작업·순번·결과·취소·삭제의 권위 | worker 결과 무검증 저장 |
| FastAPI | 내부 readiness, Agent 설정 조회, 제어 신호·삭제 처리 | 외부 클라이언트 진입점 |
| worker | Streams 소비, LangGraph, 요약·추출·검색·생성 | 회원·일반 채팅 테이블 직접 쓰기 |
| Outbox relay | 커밋된 이벤트를 Streams/알림으로 전달 | DB와 Redis 이중 쓰기 성공 가정 |

프로세스 내 background task로 장기 AI 작업을 수행하지 않는다. FastAPI 재시작과 worker 수명은 분리한다. Spring에서 일반·AI 모듈 간 Entity/Repository를 공유하지 않고 식별자·서비스 계약을 사용한다.

## 저장·전달 경계

1. Spring은 인증·학생 범위를 확인하고 세션 행을 잠근다. 원본 질문, job, thread 순번, Outbox를 하나의 PostgreSQL 트랜잭션에 저장한다.
2. Relay는 DB 행을 `SKIP LOCKED`로 임대하고 eventId를 포함해 XADD한다. XADD 후 DB 갱신 전 장애는 재발행될 수 있으므로 중복 허용·소비 멱등성을 전제로 한다.
3. Worker는 최소 데이터(jobId/eventId)로 작업을 가져와 내부 claim API에서 실행 권한·정규 입력·fencing token을 받는다. PEL 회수는 소유권을 보장하지 않는다.
4. 결과는 Spring 내부 API로 제출한다. 같은 session/job 잠금 아래 세대·lease·시도·취소 여부를 확인하고 답변·상태·Outbox를 원자 저장한다. 영구 final 이벤트는 그 이후만 발행한다.
5. Worker는 결과가 DB에서 수락되었거나 이미 종료된 작업임을 확인한 뒤 XACK한다. DB reconciliation은 Outbox 미발행·stale lease·사라진 stream entry를 재구성한다.

## 실시간 확장

일반 메시지와 AI final 알림은 durable Outbox를 거친다. 초기 Spring 1 replica에서는 로컬 STOMP broker와 Redis 이벤트 consumer를 연결한다. 다중 replica에서는 각 replica에 fanout해야 한다. 하나의 consumer group만 공유하면 특정 노드의 연결에만 전달되는 오류가 생기므로 replica별 전달 또는 외부 STOMP broker로 전환한다. 클라이언트는 항상 DB cursor 재조회로 누락을 복구한다.
AI token 조각은 비영구 Redis stream/채널에서 전달 가능하나 DB 메시지로 취급하지 않는다. 느린 구독자는 조각을 합치거나 버리고 최종 답변으로 수렴한다.

## 장애·운영 원칙

- PostgreSQL 불가: 쓰기 수락하지 않는다. Redis 불가: 이미 커밋된 Outbox를 보존하고 지연 처리한다. 인증 상태 확인 실패는 거절한다.
- Redis queue는 AOF와 noeviction, DB reconciliation을 사용한다. checkpoint Redis는 별도 인스턴스로 메모리 압박과 키 수명을 격리한다.
- Neo4j 장애는 허용된 vector-only 답변으로 낮추고, 검색 전체 실패는 자료 근거가 없음을 표시한다. 학생별 접근 검증 실패는 fallback하지 않고 거절한다.
- 내부 포트는 Compose 네트워크에만 노출한다. 로컬 Ollama는 컨테이너에서 host gateway로 접근할 수 있으나 방화벽·바인딩·인증 프록시를 확인한다.
- UTC timestamptz 저장, UI는 Asia/Seoul 변환. correlationId, jobId, eventId, queue age, retry, lease 경합, context token, 검색 지연을 계측한다. 로그에 대화·토큰·개인 기억을 남기지 않는다.
- 각 저장소는 백업·복구 절차를 별도 검증한다. tombstone/삭제 ledger를 복구 후 재적용하기 전 서비스를 개방하지 않는다.

## 주요 위험과 대응

| 위험 | 대응 | 확인 단계 |
| --- | --- | --- |
| 취소/삭제 후 늦은 게시 | DB 세대·fence 검사, attempt namespace 격리, 게시 관문 | 5~8 |
| 중복·순서 역전 | DB unique, 순번, lease, 재시도 backoff | 3~5 |
| Checkpointer 키 재생성 | 실행 시도별 격리, tombstone·쓰기 차단·반복 정리 | 6 |
| 모델 메모리·지연 | 하드웨어 확인, 동시성 1 시작, 평가 후 확대 | 1·4 |
| 다중 저장소 삭제 부분 실패 | durable cleanup job, 즉시 논리 차단, 재시도·감사 | 8~10 |
| 의존성 major 충돌 | BOM/lock/digest, 실제 조합 smoke test | 1 |
