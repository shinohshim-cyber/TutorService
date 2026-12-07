# TUT-106 Python AI 서비스 MVC 역할 분리

2026-12-04 사용자 승인. 외부 진입점은 Spring Boot, 학생 화면은 React를 유지한다. 내부 FastAPI에서는 Router가 Controller, JSON Schema가 전송/View 계약, Agent·기억/RAG/Graph Service와 Repository가 Model을 구성한다. [FastAPI 공식 다중 파일 구성](https://fastapi.tiangolo.com/tutorial/bigger-applications/)을 참고하며 의존성 버전은 변경하지 않는다.

## 구조·책임

| 위치 | 책임 |
| --- | --- |
| app/main.py | ASGI 앱 조립, 수명주기 연결, 기존 테스트의 engine factory 주입 호환 |
| app/routers | 13개 기존 내부 경로, Schema 입력·의존성 주입·서비스 호출 |
| app/schemas | Pydantic 요청 검증과 JSON 전송 타입, Service/DB 의존 금지 |
| app/services | Tutor/LangGraph·단기 기억·Context/RAG·Graph와 상태 확인 유스케이스 |
| app/repositories | 상태 확인 SQL, 체크포인트 guard/stage/lifecycle SQL, Neo4j driver/Cypher·원자적 투영 |
| app/core | 설정, 내부 JWT 검증, 자원 생성/정리, 기존 공개 오류 처리 |

Router는 SQLAlchemy/Neo4j/Redis를 직접 호출하지 않는다. Schema는 Service/Repository/Router에 의존하지 않는다. Repository는 Router/Service에 의존하지 않고 DB 쿼리/원자적 영속화 규칙을 담당한다. 사용자 요청에 따라 app/tutor.py, app/memory.py, app/rag.py, app/graph.py의 호환 파일을 제거하고 실제 Service·Schema·설정 경로를 직접 import한다. LangGraph 상태/실행·검증기와 고정 PDF parser child 경로는 유지한다.

## 보존할 계약

- HTTP 경로/메서드13개, JSON 필드·값/배열·기존 응답 필터링 없음, 비노출 문서/오류를 유지한다. 보호된11경로는 같은 service_auth 객체로 JWT issuer/audience/sub/scope/시간·bodyHash·기존16384/180000바이트 제한을 먼저 검사한다. health2개는 내부망 상태 확인용이다.
- 모델 profile/digest·token budget·동시1/공유 model slot·streaming/cancel·고정 parser timeout/kill은 변경하지 않는다. PostgreSQL DDL/Flyway·모든 lock/requirements·Java21·서비스 수/포트·원본 볼륨/비밀값은 유지한다.
- 단기 기억의 SQL을 Repository로 분리해도 Service가 기존 engine.begin 트랜잭션을 소유한다. 같은 connection을 guard→Redis saver/await→두 번째 guard→stage에 전달하고 guard/stage 사이에 별도 commit/connection을 만들지 않는다. 삭제/만료 sweep도 같은 lifecycle 잠금 아래 Redis 삭제/pin/TTL과 swept 게시를 유지한다. RedisSaver는 기존 통합 adapter로 유지한다.
- Graph 투영의 scope 행 잠금·version/token/hash·ID 충돌·삭제와 commit은 같은 Neo4j 트랜잭션에 유지한다. 조회의 고정 query·scope 필터/limit·시간 상한과 명시 schema migration/checksum을 유지한다.
- 설정/생성/정리는 수명주기로 이동하며 같은 app.state 객체·ModelSettings/클래스 identity·main.create_engine 주입 경로를 보존한다. 초기화 중간 실패와 종료 오류에도 이미 만든 자원 정리를 모두 시도한다.
- 체크포인트 기능이 설정되지 않은 상태의 인증된 memory 요청은 AttributeError/500 대신 비노출503 Memory unavailable로 응답한다. 잘못된 JWT는 여전히 먼저401로 차단한다. 이 한 가지 설정 실패 응답 개선을 명시적으로 시험한다.

응답 Schema의 타입 힌트는 기존 가변 내부 JSON을 자동 필터링/재직렬화하지 않는다. 이번에 모든 응답을 새 엄격 검증 모델로 강제하거나 내부 worker 프로토콜/메모리 정책을 다시 설계하지 않는다.

## 검증

기존 Python 전체 시험과 추가 계층/13경로·JWT scope/bodyHash/크기·오류/자원 수명주기·Repository의 동일 connection 및 Neo4j 트랜잭션 경계를 검증한다. 원본 쿼리/핵심 Agent 메서드의 이동은 내용 보존을 대조한다. 실제9서비스에서 AI/단기·Context/장기 기억/RAG/Graph/모델 잠금/UI를 순차 회귀하고 마지막 소유 fixture·원래 모델 설정 정리를 확인한다. 최신 커밋의 필수 Linux CI를 확인한다. 가상 모델 프로토콜과 실제 모델 품질/부하를 구분하며 미실행 보안/부하/복원은 완료로 보지 않는다.

## 구현·초기 검증 기록

main을29줄의 조립 지점으로 줄이고 routers5개+서비스 의존성, schemas의 요청 모델/JSON 응답 타입, services4기능+health, repositories의 체크포인트/Graph/health를 분리했다. 설정·JWT·오류·자원 수명주기는 core에 두며 초기에는 기존4모듈을 호환 import 파일로 보존했으나 아래 후속 정리에서 제거했다. worker는 새 직접 import를 사용하고 LangGraph/PDF child 실행 경로는 유지한다. Neo4j 고정 쿼리와 체크포인트 SQL 리터럴 집합, Tutor State/실행 및 Rag 클래스 본문을 원본과 대조해 변경이 없음을 확인했다. 로깅 모듈 이름은 구현 이동에 따라 달라지지만 사용자 본문/DB 오류 원문을 기록하지 않는 정책은 유지한다.

기존 Python 시험66 PASS/Windows flock1 SKIP, 추가 계약/경계/트랜잭션56개까지 포함한 최종 로컬122 PASS/1 SKIP다. 최초 중간 실행에는 pytest cache 권한 경고1이 있었으며 최종 실행은 쓰기 cache를 비활성화했다(시험은 생략하지 않음). 진입점 전환 명령의 첫 실행 경로 오류는 즉시 수정했고 최종 main으로 전체 시험을 다시 수행했다. 최초 중간 시험 결과를 최종 구성의 근거로 대체하지 않는다. 실제 회귀와 최신 head CI의 최종 결과는 본 이슈/초안 PR에 기록한다.

## 2026-12-07 불필요 파일 정리

사용이 끝난 일회성 스크립트 outputs/refactor-ai-mvc.py, outputs/finalize-ai-entry.py, outputs/prepare-ai-pr.py, outputs/security/finalize-minimal-pr.py와 outputs/ai-mvc-original/의 main.py, tutor.py, memory.py, rag.py, graph.py 중복 원본을 정리했다. 중복 원본5개는 283ca5a 커밋의 파일 내용 및 relocation.json의 해시와 일치함을 확인했다. 삭제9개 파일의 경로·크기·해시는 로컬 outputs/source-cleanup-20261207.json에 기록했고 기존 검증 결과와 relocation.json은 유지했다.

app/rag_parser.py, app/services/memory.py, app/services/rag.py의 미사용 import6개를 제거했다. 최초 정리에서는 기존4개 호환 모듈을 시험·검증 스크립트가 사용하므로 유지했으며, 이후 사용자 요청으로 아래와 같이 참조를 이관하고 삭제했다. 진행 중인 MVC 변경 및 .gitattributes/.editorconfig 설정은 보존했다.

정리 후 Python 전체 시험122 PASS/1 SKIP(Windows의 Linux flock 시험), 소스·Git 이력 보안 검사 PASS, git diff --check PASS를 확인했다. 실제 서비스 통합 회귀는 이번 정리에서 재실행하지 않았다. 이전 단기 기억 회귀의503 및 재시도 TimeoutError는 해결되지 않았으며 TUT-106 전체 완료를 의미하지 않는다.

## 2026-12-07 호환 파일 제거

사용자 요청으로 app/tutor.py, app/memory.py, app/rag.py, app/graph.py의 재수출 전용 파일4개를 삭제했다. tests의 context/graph/memory/rag/tutor/worker6개 파일 및 scripts/verify-memory.py의 컨테이너 내부 실행 코드까지 Service·Schema·core의 실제 정의 경로로 변경했다. Router·Worker는 이미 새 경로를 사용한다. app/main.py는 ASGI 실행 진입점이므로 유지한다.

삭제된 호환 경로의 클래스 동일성 시험은 제거하고 기존 Graph migration 파일·checksum 확인은 유지했다. 기능·보안·트랜잭션 시험은 그대로 실행한다. 개발 코드·테스트·검증 스크립트에서 삭제 경로의 참조가 없는지 확인하며 외부 비공개 스크립트가 이전 경로를 사용한다면 새 경로로 변경해야 한다.

삭제 후 검증: Python 전체122 PASS/1 SKIP(Windows의 Linux flock), 저장소 Python79개 파일 구문 및 삭제 경로 참조 검사 PASS, 소스·이력 보안 검사 PASS, git diff --check PASS. 실제 서비스 통합 회귀는 재실행하지 않았고 앞서 기록한503/TimeoutError는 미해결이다. 로그는 로컬 outputs/remove-ai-facades-pytest-20261207.log에 보관한다.

## 2026-12-07 실제 단기 기억 장애 회귀 수정

수정 전 진단에서 Redis 장애 요청의 JVM 스레드가 학생 행 잠금 획득을 기다리는 것을 확인했다. 고정 redis-py7.4.1의 기본3회 backoff가 Redis 작업 중 잡힌 잠금을 오래 유지할 수 있었다. Redis 재시작 후에는 실제 주소가 바뀌었으나 Lettuce가 이전 주소로 재연결을 반복했고, 후속 정상 작업 등록도503이었다. 이 실행의 재시작 후 memory/load는 정상 복원됐으므로 이전 최초503을 같은 원인으로 단정하지 않는다.

ShortMemory의 Redis 자동 재시도를0회로 명시하고 세션 sweep 전체를5초로 제한했다. timeout/취소 시 같은 DB 트랜잭션이 rollback된 뒤 잠금을 풀며, 삭제 ledger는 Redis 정리 완료 후에만 갱신한다. 다음 maintenance tick에서 재시도한다. CheckpointPin 전용 Netty DNS 캐시 최대1초/실패 캐시0초 및 재연결1초를 적용하고 resolver/ClientResources 종료를 연결했다. 의존성·SQL/Flyway·키/모델·Java21·볼륨은 변경하지 않는다.

Python124 PASS/Windows flock1 SKIP, Java21 JUnit25 PASS. 새 timeout 시험2개는 SCAN/삭제 정지 시 취소→rollback, 미완료 ledger 미갱신 및 다음 시도의 정상 commit을 검증한다. 실제 verify-memory 전체 PASS(104.547초): Redis 장애 enqueue0.797초/503·작업 미등록, 복구 후 새 작업/기억 삭제·학생 격리/탈퇴/권한, 재시작·TTL·취소·stale saver·경합을 통과했다. 소유 fixture와 중지한 worker는 검증 스크립트의 finally에서 정리·복구했다. 나머지 회귀/최신 CI는 진행 중이며 로컬 ignored outputs/ai-mvc-regression-20261207-r1에 원본 로그를 보관한다.

## 2026-12-07 AI 주소 변경 조건 보강

83304a5에서 로컬11개 실제 통합 검증(960.391초), UI4개와 필수 Linux CI47723117670이 통과했다. 그러나 후속 강제 IP 변경 시험은 ready 이후 memory/load503으로 실패했다. 최초 재시작503을 단순히 미재현으로 남기지 않고 신선한 JVM DNS 캐시와 AI 주소 변경 조건을 고정해 확인했다. 성공한 기존 CI가 해당 조건을 검증했다는 의미는 아니다.

backend/java-security.properties를 JDK 기본 보안 설정에 병합해 HTTP 클라이언트의 양성 DNS 캐시1초/음성0초를 적용한다. Redis 전용 Netty DNS 정책과 함께 두 경로를 구분한다. verify-memory의 최초 재시작은 소유 label·nonce의 volume 없는 임시 컨테이너로 이전 IP를 예약해 다른 주소를 강제하고 기억 복원을 확인한다. 준비 상태 또는 클라이언트 timeout을 늘리거나 실패 요청을 재전송해 숨기지 않는다. finally에서 예약 컨테이너와 소유 fixture를 정리하고 서비스·worker를 복구한다. 보강 후 실제 시험과 새 head CI 결과는 TUT-106/PR15에 기록한다.

## 브랜치·범위

[TUT-106](https://gad03302.atlassian.net/browse/TUT-106), feature/TUT-106-ai-mvc-structure, 선행 초안 PR14의283ca5a 기준이다. develop 대상 새 초안에는 선행 PR13/14의 미병합 변경도 포함되므로 AI MVC 고유 diff는283ca5a 이후라고 명시한다. 선행 PR/브랜치를 수정하거나 병합하지 않는다. 완료는 필수 검증과 develop 병합 이후다. 기존 보안 잔여는 이전 이미지의 검사 기록이며 이번 새 AI 이미지에 자동 승계하지 않는다.
