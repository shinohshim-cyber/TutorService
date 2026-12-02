# 6단계 AI 단기 기억 결과

2026-12-02(Asia/Seoul), TUT-9/WBS06.01~06.05/TUT-63~67. 브랜치 feature/TUT-63-redis-short-memory, base develop. Java21과 일반 채팅을 유지한다. 필수 원격 CI·병합 근거는 PR/Jira에 연결한 뒤 완료 처리한다.

## 구현 결과

- AsyncRedisSaver0.6.0을 전용 Redis JSON/Query에 연결하고 LangGraph 대화 state 그래프가 checkpoint·pending write·latest pointer·registry를 생성하도록 구성했다. 고정 index revision1과 schema marker를 확인하고 비파괴 setup한다.
- 업무 thread와 구분한 저장용 session-job-attempt-fence ID로 실행을 격리한다. 제한 DB 함수가 사용자→session→job을 잠근 상태에서 현재 worker/세대/attempt/fence·lease·계정·tombstone을 검사한다. 모델 호출은 잠금 밖에서 수행한다.
- 원본 질문은 Spring이 결정한다. 완료 후보의 config/answer hash를 DB에 등록하고 답변 수락과 accepted head 승격을 같은 트랜잭션으로 처리한다. 신규 worker는 기억 저장 거절 시 결과를 제출하지 않는다. terminal 후보는 정리한다.
- 새 작업 등록 전에 관련 키를 pin한다. 최종 terminal 시각+24시간을 절대 만료로 적용하며 조회·재접속은 연장하지 않는다. active 작업이 있으면 이전 완료 시각을 적용하지 않는다. 만료/키 유실 시 빈 문맥으로 시작하고 과거 원본을 자동 재주입하지 않는다.
- 삭제·탈퇴는 head/게시를 즉시 차단하고 별도 checkpoint cleanup ledger를 기록한다. Redis 관련 키를 삭제한 뒤에만 DONE으로 갱신한다. Redis 장애 중에도 DB 삭제 차단은 유지하며 최초 ready/기억 요청 전에 DB 기반 복원 sweep을 수행한다.
- worker에는 checkpoint Redis/DB 자격을 주지 않는다. 별도 tutor:memory scope와 본문 hash JWT를 사용하고 tutor_ai는 원본/업무 테이블 직접 권한 대신 제한 함수 EXECUTE만 사용한다.

## 변경 파일

| 영역 | 주요 파일 |
| --- | --- |
| Python | app/memory.py, checkpoint_schema_v1.py, main.py·tutor.py·worker.py, tests/test_memory.py·test_worker.py, 해시 prod/dev lock |
| Backend | CheckpointPin, AiGateway·AiJobsService·AiJobRepository·AiJobsController·JobDtos |
| DB | V6__short_term_memory.sql, V7__checkpoint_cleanup_ledger.sql. 이미 적용한 migration을 덮어쓰지 않고 후속 ledger를 별도 추가 |
| 실행/검증 | Compose의 전용 자격 전달, verify-memory.py, verify-ai-async.py, verify-environment.py, 필수 CI |
| 문서 | AGENTS·README·TASKS·SHORT_MEMORY_DESIGN·AI_AGENT_DESIGN·MEMORY_POLICY·DATABASE·API_SPEC·ARCHITECTURE·SECURITY·LOCAL_SETUP·TEST_PLAN 및 본 보고 |

## 검증 결과

Java21 Gradle build/JUnit8개, Python20개가 통과했다. Python은 기존16개와 UTF-8/완전한 문답 쌍/600바이트 경계3개, 체크포인트 저장 거절 후 결과 미제출1개를 검증했다. 해시 lock의 설치 패키지67개 호환도 확인했다.

실제 PG/Redis/Saver의 verify-memory.py8개 그룹을 통과했다. 실제 네 종류 key, 후보 비공개·다른 답변 hash 승격 거절, 프로세스 재시작과 승인 state 복구, TTL/active pin·완료/등록 경합·Saver 읽기 비연장·만료, 취소/삭제와 직접 FastAPI stale guard, 새 fence·save/delete barrier, Redis 장애/복구·별도 ledger, 학생 범위/탈퇴·최소 DB 권한을 검증했다. 소유 fixture UUID와 자격정보만 정리하며 볼륨/전체 Redis는 초기화하지 않는다. 이후 최종 회귀·실제 모델 및 원격 CI 결과는 TEST_PLAN/Jira의 최신 기록을 따른다.

기존 verify-ai.py의 실제9개 경합/장애 그룹을 다시 통과했다. --live에서 실제 gemma4:e2b/Ollama 고정 설정으로 한국어 분수 풀이·3/4·답변398바이트와 DB 승인 head를 저장했다. enqueue부터 완료 관측75.25초, attempt1이었다. CPU 개발 PC의 표본1개로 지연 SLA/p95·학습효과를 의미하지 않는다. 환경 검증은8서비스·비공개 포트·Redis JSON/Query·pgvector/DB 역할·Neo4j와 Flyway1~7의 재실행을 확인한다. 기존 회원/일반 채팅·frontend 회귀는 원격 필수 CI에서 최종 확인한다.

중간 실패는 통과로 세지 않았다. SQLAlchemy asyncio의 greenlet 의존성을 해시 lock에 추가했고, LangGraph subgraph 예약 namespace와 저장 실행 ID를 분리했다. 내부 HTTP/1.1을 명시하고 Redis 연결 시간 제한/연결 단절 시 거절을 적용한 뒤 재시작·장애 경로를 다시 검증했다.

## 제약과 다음 작업

현재 state는 기존 모델 예산에 맞춘 최근 최대2문답/600 UTF-8바이트다. 7단계의 최근10개·4,000 token 기준 압축·rolling summary가 아니다. 실패한 모델 호출의 중간 token을 이어 생성하지 않으며 승인 state를 복구하고 새 attempt에서 생성한다. 원본 DB 이력은 별도로 보존한다.

초기 worker1/Spring1이다. 운영 부하/다중 Spring·전체 백업/재해 복구·TLS/키 교체·학생의 장기 기억 관리 UI는 후속 범위다. Redis 백업 복원은 writer 중지→DB 삭제 ledger 확인→sweep→재개 절차를 따른다. 세션/최소 tombstone 메타데이터의 보관과 백업 물리 만료는 별도 정책이다.

다음은 사용자 확인 후7단계 Context Engineering이다. 실제 num_ctx4096을 우선한 입력/출력 예산, 최근10개 상한·완전한 문답 쌍, rolling summary·출처 범위, 압축 실패/초장문/삭제 일관성을 검증한다. 장기 기억·Vector RAG·GraphRAG는8~10단계다.
