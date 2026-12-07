# 6단계 단기 기억 구현 계약

2026-12-02, WBS06.01~06.05/TUT-63~67. Java21과 5단계 비동기 계약을 유지한다. Context Engineering/요약·장기 기억/RAG는 후속 단계다.

## 권위와 격리

LangGraph AsyncRedisSaver 0.6.0을 전용 checkpoint-redis(JSON/Query)에 구성한다. worker에는 checkpoint Redis/DB 자격을 주지 않는다. Spring 내부 인증을 통과한 기억 요청만 FastAPI로 전달한다. FastAPI adapter는 Flyway가 정의한 제한된 SECURITY DEFINER 함수로 사용자→session→job을 잠그고 현재 worker/attempt/fence/generation·lease·계정·tombstone을 재검사한다. tutor_ai에는 함수 EXECUTE만 추가하고 원본/업무 테이블 직접 권한을 추가하지 않는다. Saver의 쓰기·pending writes·읽기·정리는 이 관문 밖에서 호출하지 않는다. DB 잠금은 짧은 Redis 작업 동안만 유지하며 모델 호출 중에는 유지하지 않는다.

서버가 저장용 execution thread ID를 session-job-attempt-fence로 발급하여 namespace를 격리한다. 업무 thread ID와 구분하며 LangGraph의 checkpoint_ns는 subgraph용이므로 빈 값을 사용한다. 완료 후보는 같은 관문에서 DB에 등록하고, Spring이 답변을 수락하는 트랜잭션에서만 accepted head를 승격한다. 취소·실패·삭제 후보는 다음 질문에서 읽지 않는다. 새로운 attempt는 승인 head만 로드하며 실패한 실행의 모델 호출을 이어서 게시하지 않는다. 재시작 후 승인된 대화 state의 복구를 지원한다.

## 상태와 수명

저장 state는 검증된 최근 문답 쌍이다. 기존 모델 입력 한도(문답 최대2쌍/600 UTF-8바이트)를 유지한다. 이는 7단계 rolling summary/토큰 예산 구현이 아니다. head 만료/키 유실 시 빈 문맥에서 시작하며 과거 원본을 자동 재주입하지 않는다.

enqueue는 session 잠금 아래 승인 head의 관련 키를 먼저 PERSIST한다. Redis 장애 시 새 작업 등록은503으로 실패하여 pin 없는 active 작업을 만들지 않는다. 최종 terminal 시각을 DB에 기록한다. 활성 QUEUED/RUNNING/RETRY_WAIT가 없을 때 완료 시각+24h를 절대 만료 시각으로 적용한다. 읽기/재접속은 연장하지 않는다. 수명 정리기는 같은 DB 잠금 아래 현재 active 상태를 재확인하여 이전 완료 callback이 새 pin을 덮어쓰지 못하게 한다. Saver 기본 읽기 TTL 갱신은 사용하지 않는다.

## 정리와 복원

취소/실패 attempt와 이전 head namespace는 정리한다. 세션 삭제·탈퇴는 DB에서 즉시 읽기/쓰기/게시를 막고 Redis 관련 key 전체를 재시도 정리한다. 원본 cleanup과 별도로 V7의 ai_checkpoint_cleanup ledger를 PENDING으로 기록하고 Redis 삭제 후에만 DONE으로 갱신한다. Redis 장애 동안도 논리 차단을 유지한다. 정리기는 삭제된 세션의 DB tombstone을 우선 확인한다. FastAPI의 최초 ready/기억 요청 전 DB 기반 sweep을 완료해야 writer가 열린다. Redis 백업 복원은 writer를 중지하고 DB 상태 기반 정리를 실행한 후 개방한다. 임의 복원 후 writer를 먼저 실행하는 운영은 지원하지 않는다.

## 검증 게이트

추가 주소 변경 재현에서 JVM HTTP 클라이언트의 이전 AI 주소 캐시로 memory/load503을 확인했다. backend/java-security.properties를 JDK 기본 보안 설정에 단일 `=` 방식으로 병합해 JVM 양성 DNS 캐시1초/음성0초를 적용한다. 기존 JDK 보안 제공자·알고리즘 정책을 덮어쓰지 않는다. 정식 verify-memory는 첫 기억 요청 전에 backend를 재시작하고, volume/공개 포트 없는 소유 임시 컨테이너로 AI의 이전 IP만 예약해 주소가 실제 바뀌었음을 확인한다. 준비 상태 후 기억 복원이 성공해야 통과하며 finally에서 소유 label을 확인한 예약 컨테이너를 삭제하고 서비스를 복구한다. Redis 클라이언트의 DNS 캐시 설정과 JVM HTTP DNS 설정은 별도로 관리한다.

2026-12-07 장애 회귀 보완: DB 행 잠금을 잡은 Python Redis 호출에는 명시적으로 자동 재시도0회를 적용한다. 세션 sweep은5초 내 취소되어 트랜잭션을 rollback하고 다음 maintenance tick에서 재시도한다. 삭제 ledger는 모든 Redis 정리가 끝난 경우에만 DONE이다. Java 체크포인트 전용 클라이언트의 DNS 캐시는 최대1초, 재연결 간격은1초로 제한해 Compose 재시작의 IP 변경을 반영한다. 클라이언트 자원과 resolver는 종료 시 정리한다. Redis 장애 enqueue는10초 내503 및 새 작업 미등록을 실제 시험하며 Redis health 회복 이후 새 작업·기존 tombstone 처리를 다시 검증한다.

근거: [Redis 재시도 정책](https://redis.io/docs/latest/develop/clients/redis-py/produsage/), [Netty DNS TTL 설정](https://netty.io/4.2/api/io/netty/resolver/dns/DnsNameResolverBuilder.html). 고정 redis-py7.4.1의 기본3회 backoff와 장애 중 DB 잠금 대기, 복구 후 이전 IP 재연결을 실제 로그로 확인했다. 재시작 직후 memory/load503은 이번 최초 재현에서는 발생하지 않았으며 전체 회귀 결과와 구분한다.

실제 Redis JSON/Query와 고정 라이브러리의 checkpoint/pending-write/pointer/registry key를 확인한다. 재시작·승인 head 복구, 만료 후 빈 state, 읽기 TTL 비연장, 완료+24h, 활성 pin/완료 경합, 취소/삭제/탈퇴·stale saver 거절·전체 key 정리, Redis 장애/복원 차단과 기존 5단계 회귀를 검증한다. 실제 실행 전 통과로 기록하지 않는다.

근거: [Redis Saver 0.6.0 TTL](https://redis-developer.github.io/langgraph-redis/v0.6.0/user_guide/ttl.html), [AsyncRedisSaver](https://redis-developer.github.io/langgraph-redis/v0.6.0/api/checkpoint_saver.html).
