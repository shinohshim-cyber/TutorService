# 보안 및 개인정보 설계

AI3개 서비스는 [권한 제한 계약](AI_RUNTIME_HARDENING.md)에 따라 UID10001/read-only를 유지하고 capability ALL 제거 및 no-new-privileges를 명시한다. `verify-ai-hardening.py`로 실제 PID1/exec/child의 NoNewPrivs=1·5개 capability 집합=0·UID/GID와 root/raw socket 거절·필수 tmpfs 쓰기를 검증한다. 서비스/fixture 재생성 뒤에도 다시 검사한다. 이 조치는 CVE 수정이나 공급자 미수정 항목의 예외 근거가 아니며 raw/별도 보안 차단을 유지한다.

TUT-99의 원본 SBOM/Grype 결과와 공급자 근거 판정은 [보안 패치 기록](SECURITY_REMEDIATION.md)과 [판정 계약](SECURITY_ASSESSMENT.md)을 따른다. 원본 finding은 삭제하지 않으며 별도 판정도 정확한 이미지·배포판/source package·CVE·파일 무결성·유효기간을 요구한다. no-dsa/비공개 네트워크/개발 전용이나 단순 코드 검색은 예외 근거가 아니다. 미지원·불일치·만료는 unresolved로 차단한다.

12단계 개인정보 운영 범위는 사용자 확인된 **개발·검증 전용/가상 데이터만**이다. [정책 dev-only-v1](PRIVACY_POLICY.md)의 원본/백업 기한과 일반 채팅·교사 권한 기준을 적용한다. 실서비스/실제 학생 처리는 이번 승인에 포함되지 않는다.

TUT-99 의존성/컨테이너 패치·SBOM 범위·원본 차단 및 항목별 검토 기준은 [보안 패치 기록](SECURITY_REMEDIATION.md)을 따른다. 기능 회귀/CI 성공과 High/Critical 보안 게이트는 별도로 판정한다. 내부 네트워크·비root·개발용이라는 이유로 취약점을 일괄 제외하지 않는다.

프런트엔드는 요청 시작 시 인증 주체의 세대와 access credential을 잡고, CSRF 대기 후·401 refresh 재시도 전후·응답 JSON 반영 전에 같은 주체인지 검사한다. 로그아웃도 같은 검사를 수행한다. 같은 사용자의 정상 토큰 rotation은 허용하고, 계정 변경 후 이전 요청은409로 중단한다. 오래된 refresh 응답은 새 로그인 상태를 덮어쓸 수 없다. 서버의 인증 주체/자원 ACL 검증은 그대로 적용한다.

11단계 overview는 학생 인증 주체만 집계하며 studentId 등 query를 거절한다. 현재 source/TTL/revision·계정/문서 ACL을 적용하고 일반 채팅·본문·이메일·학생 간 비교/능력 추론을 집계하지 않는다. 교사에게 AI/기억/분석 메뉴를 제공하지 않으며 API에서도 학생 역할을 검사한다. 메뉴 hash는 허용된 화면 이름만 사용하고 개인 정보/토큰을 저장하지 않는다. 사용자 전환 시 요청 세대/cleanup으로 이전 집계·관계 응답을 차단한다.

10단계 graph는 사용자 입력 Cypher·관계·studentId 필터를 받지 않는다. 내부 tutor:graph/bodyHash JWT/30초로 고정 API만 호출하고 Pydantic은 payload/허용 ID/DAG/2hop 경계를 검증한다. Neo4j metadata만 반환하며 최종 본문·label·ACL·현재 version/token은 PG에서 재검증한다. 본인 Student/Observation만 조회하고 학생 경유 관계를 만들지 않는다. 그래프에는 대화/기억 본문·이메일·토큰을 기록하지 않는다. Community 기존 내부 자격을 사용하며 제한 RBAC 구현을 주장하지 않는다. 삭제 실패 중에도 PG deny와 tombstone CAS가 우선한다.

9단계 TXT/PDF는 원본128KiB·JSON180,000바이트·추출32KiB·20페이지·100청크로 제한한다. UTF-8/확장자/MIME/시그니처·민감정보·active/encrypted PDF를 검사하고 subprocess10초/CPU8초/주소 공간384MiB, 컨테이너 read-only/tmpfs 제한을 적용한다. OCR/URL 다운로드/임의 shell 실행은 제공하지 않는다. owner는 인증 주체, 공유는 소유자의 명시 grant이며 SQL ACL→현재 revision→응답/체크포인트/결과 재검증을 적용한다. 임베딩 모델 digest/유한 비영1024차원·truncate=false를 검사한다. 자료는 지시가 아닌 인용 데이터, UI는 React text로 렌더링한다. 삭제/회수는 영향 학생 epoch와 모든 head/진행 실행을 무효화한다. 이미 권한이 있을 때 전달된 원본 대화의 소급 삭제는 별도 대화 삭제 정책이다. 초기 개인정보 규칙은 완전한 탐지 보장이 아니며 운영 정책은12단계에서 검증한다.

8단계 memory-worker의 AI_MEMORY_WORKER_JWT_KEY는 기존 생성 worker/FastAPI 키와 분리한다. JWT issuer=tutor-memory-worker, subject=memory-worker, audience=tutor-spring, scope=memory:worker, 유효30초와 bodyHash를 검증한다. worker는 DB/Redis 자격이 없고 내부 네트워크에서 Spring을 통해 검증된 원문4개씩 받는다. FastAPI tutor_ai는 memory 테이블 SELECT 권한이 없다. 학생 CRUD는 인증 주체/revision으로 제한하고 수정/삭제는 모든 세션 epoch/head/실행을 무효화한다. 저장·체크포인트 관문에서 만료/정정·유효 출처를 다시 확인한다. 민감정보 source 제외·비밀/연락/건강/성격 필터는 보수적 규칙이며 완전한 개인정보 판별기를 보장하지 않는다. 실제 학생 자료 운영 전12단계 정책/보안 검증을 수행한다.

7단계 summary는 출처 있는 인용 데이터로만 전달하고 고정 system 규칙에 합치지 않는다. 추출형 요약이 새로운 개인정보/사실을 만들지 않도록 원문 인용·길이·lineage를 제한한다. 본인 context reset과 세션 삭제는 세대/fence·이벤트/예약을 무효화한다. 실제 usage가 보수 추정/예산을 넘으면 답변/head 수락을 차단한다. NoTruncationTransport는 고정 Ollama client 요청에 truncate=false/shift=false를 전달한다. 요약/질문/토큰은 로그에 기록하지 않으며 운영 metrics는 수치만 저장한다.

6단계 단기 기억은 [SHORT_MEMORY_DESIGN](SHORT_MEMORY_DESIGN.md)에 정의한다. worker에 checkpoint Redis/DB 자격을 주지 않는다. 별도 tutor:memory scope의 본문 hash JWT와 실행 worker/attempt/fence/세대·활성 계정·lease를 검사한다. FastAPI는 DB 행 잠금을 보유한 짧은 Redis 작업만 수행한다. 제한 SECURITY DEFINER 함수는 search_path 고정/PUBLIC EXECUTE 회수, tutor_ai에 원본/업무 테이블 직접 권한 없음이 원칙이다. 삭제 DB tombstone이 Redis 복원보다 우선한다.

이 문서는 구현 요구사항이며 법률 검토 완료를 의미하지 않는다. 실제 운영 전 대상 연령·기관 역할·처리 근거·원본 및 백업 보관 기간·정보주체 권리 절차를 확정한다. 개발 fixture는 가상 학생 데이터만 사용한다.

## 인증·토큰

2단계 구체 계약과 운영자 선생님 초대 절차는 [AUTH_DESIGN](AUTH_DESIGN.md)을 따른다. JWT/Refresh/회원·관계 상태 검사는 Spring 외부 API에서 공통 적용한다. 3단계부터 WS 토큰 만료·로그아웃·탈퇴·관계 회수 종료를 구현·검증했다.

- 비밀번호는 Spring BCrypt로 저장한다. 초기 cost 12 후보를 하드웨어에서 측정한다. BCrypt의 72바이트 제한을 UTF-8 기준으로 검증하고 조용한 절단을 금지한다. 최소 길이·로그인 rate limit·일반화된 오류를 적용한다.
- Access JWT 초기 수명 15분, refresh family 절대 수명 14일은 후보다. JWT 서명 알고리즘 allowlist, iss/aud/exp/nbf/sub/jti/kid를 검증한다. 키는 환경변수 또는 배포 secret 주입으로 관리하며 코드·이미지·로그에 넣지 않는다.
- Refresh는 256-bit 이상 CSPRNG opaque 값이다. Redis에는 원문 대신 별도 환경 secret을 쓰는 HMAC-SHA256 digest와 family/jti/user/만료/소모 상태만 저장한다.
- Rotation은 Lua 등 원자 연산으로 구 토큰 소비 확인·상태 변경·신 토큰 등록을 함께 처리한다. 이미 소비된 토큰 재사용은 해당 family 전체 폐기와 보안 기록을 남긴다. replay 감지를 위해 사용된 digest도 family 만료까지 보존한다.
- 프런트엔드는 refresh를 Secure/HttpOnly/SameSite cookie, access token을 메모리에 유지한다. cookie 경로는 auth endpoint로 제한한다. refresh/logout은 Origin allowlist와 CSRF token을 함께 검증한다. CORS wildcard+credentials를 금지한다.
- 다중 탭 refresh는 client single-flight로 조정한다. 모호한 동시 재사용을 무조건 성공시키는 grace window를 두지 않는다. 응답 유실 시 재로그인이 필요할 수 있음을 UI에서 처리한다.
- logout/탈퇴/중요 권한 회수는 Redis family/session 상태를 폐기하고 WS를 종료한다. Access JWT의 즉시 회수가 필요한 경로는 session version/deny 상태를 검사한다. Redis 검증 불가 시 refresh·보호 경로는 fail closed다.

## 인가

학생·선생님 역할과 담당 관계를 모두 확인한다. 선생님 가입 요청만으로 실제 역할을 부여하지 않는다. 담당 관계는 검증된 초대·수락 기반이다. 기억·AI 대화·학습 취약점은 학생 본인에게만 공개한다. 선생님 접근은 별도 근거와 명시 권한 기능을 설계하기 전 거절한다.
REST path, WS SEND/SUBSCRIBE, 이벤트 fanout, 내부 job claim, DB 검색, graph 탐색에 같은 범위 검증을 적용한다. 존재하지만 비접근인 ID는 404로 처리해 열거를 줄인다. 삭제·정지·관계 해제 상태를 캐시 무효화와 연결 회수에 반영한다. cursor와 replyTo도 권한 대상이다.

## WebSocket·내부 통신

3단계 구현은 CONNECT JWT 원문을 인증 후 header에서 제거하고 본인 user queue만 구독시킨다. SEND/구독/outbound의 세션·범위를 검사하고 관계 해제/탈퇴 after-commit 및 family 폐기 이벤트로 기존 연결을 닫는다. 만료/저장소 장애는1초 주기 재검사로 회수한다. nginx 접근 로그는 query를 제외한 URI만 기록한다. 상태 없는 JWT 요청에서 매번 CSRF 인증 전략으로 쿠키를 교체하지 않도록 설정하며, CSRF 쿠키가 인증 GET 이후 유지되는 회귀와 누락/Origin 거절을 함께 검증한다.

TLS, handshake Origin allowlist, STOMP CONNECT JWT, frame 최대 크기·SEND rate limit·heartbeat·연결 수 제한을 설정한다. 토큰 query 전달과 client 임의 sender/user destination 지정을 금지한다. 만료 시 연결을 종료한다. broker destination을 명시 allowlist로 제한한다.
FastAPI/Redis/PostgreSQL/Neo4j/Ollama는 외부 공개하지 않는다. 내부 JWT는 외부와 다른 audience/scope/서명 키를 사용한다. Docker private network는 인증을 대신하지 않는다. DB/Redis 최소 권한·서비스별 계정·내부 인증·필요 시 TLS를 적용한다.

## AI 및 RAG 보안

5단계는 [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)의 별도 AI_WORKER_JWT_KEY를 worker/Spring에만 주입한다. FastAPI용·외부 Access JWT는 worker 권한으로 사용하지 않는다. 내부 경로만 별도 stateless 인증 체인이며 외부 API의 CSRF/Origin 검증을 유지한다. worker에는 DB 접속 자격정보를 주지 않고 Redis에는 ID 이벤트만 넣는다. claim/heartbeat/preview/result/failure는 DB 학생·session·job 상태/세대/attempt/fence/worker UUID/lease를 검증한다. 삭제는 tombstone과 cleanup으로 원본을 정리하며 조회를 즉시 차단한다. raw token·질문·출력은 로그에 남기지 않고 preview는 DB/Redis 본문으로 저장하지 않는다. 상태 변경 후 outbound에서도 preview를 재검사한다. 초기 worker1·Spring1이며 운영 TLS/서비스 키 교체·부하/백업 검증은12단계다.

4단계 AI 기본 계약은 [AI_BASIC_DESIGN](AI_BASIC_DESIGN.md)을 따른다. Spring은 현재 DB의 학생 역할·세션 소유권으로 범위를 결정한다. 별도32바이트 서비스 키와 최대30초 HS256 JWT의 issuer/audience/sub/scope/시간/jti/bodyHash를 FastAPI에서 확인하며 외부 Access를 재사용하지 않는다. FastAPI와 Ollama의 호스트 포트는 새로 공개하지 않는다. LangSmith tracing은 비활성화하고 Agent에 도구·일반 채팅·기억/RAG를 연결하지 않는다. React는 답변을 일반 텍스트로 escape하여 표시하며 HTML을 직접 렌더링하지 않는다. 질문2,000바이트·완료 원본2쌍/600바이트·출력8,000바이트를 제한하고 실제 모델 digest를 검사한다. 모델 대기 중 계정 탈퇴·실행 lease 만료/새 fence가 발생하면 최종 저장을 거절한다. 세션 삭제/취소·파생 기억 정리는5단계 이후이며 현재 완료로 주장하지 않는다.

프롬프트·자료·기억은 신뢰할 수 없는 데이터다. prompt injection으로 지침이나 검색 필터를 변경할 수 없게 server scope를 고정한다. 파라미터화 SQL/Cypher와 고정 tool schema만 사용한다. 모델 출력은 HTML sanitize 및 안전한 Markdown 렌더링을 거친다. 임의 파일·shell·네트워크 도구를 제공하지 않는다.
체크포인트 serializer는 임의 코드 실행 가능한 객체 복원을 허용하지 않으며 라이브러리 보안 공지·safe serializer 지원을 확인한다. 사용자 입력을 checkpoint namespace/filter key로 직접 쓰지 않는다. 요약·추출 후보는 schema, 출처, generation, memory_epoch 검증 후만 게시한다.
자료 업로드는 MIME/시그니처·크기·파서 timeout·압축 폭탄·악성 파일·경로 traversal을 검증한다. 저장 경로는 서버 발급 ID이며 이름을 실행 경로로 사용하지 않는다.

## 개인정보·삭제·운영

대화·기억·학생 식별자·token을 로그·trace payload에 기록하지 않는다. 감사 로그에는 행위 종류, 주체의 최소 식별자, 대상 ID, 결과·시각만 기록하며 접근을 제한한다. 기억은 처리 목적에 필요한 정보만 추출하고 민감정보는 제외한다.
2단계에서는 중복 email의 DB 오류 DETAIL에 식별자가 포함되는 것을 확인해 Hibernate JDBC 오류/바인딩 로그를 비활성화하고 PostgreSQL 오류 verbosity=terse, 오류 SQL/파라미터 출력 제한을 적용한다. API는 공통 오류로 응답한다. 실제 중복 가입 후 backend/PostgreSQL 로그에 해당 fixture 식별자·비밀번호·초대 원문·토큰이 없는지 통합 테스트한다. Refresh replay는 비밀정보 없이 보안 이벤트만 기록한다.
삭제는 DB tombstone으로 즉시 차단하고 Redis checkpoint·staging·vector·Neo4j·캐시·출처 요약을 정리한다. worker 재시도·오프라인 결과·백업 복원으로 데이터가 부활하지 않게 ledger를 적용한다. backup 물리 만료와 처리 의무는 운영 전에 확정한다.
의존성은 BOM/lock/digest로 고정하고 SBOM·secret scan·npm audit/pip audit/Java 취약점 점검을 CI에 구성한다. 스캔 결과의 오탐·예외는 근거·기한을 기록한다. 출시 차단 항목은 테스트 실패, 권한 누출, 취소·삭제 후 재생성, 미해결 critical 취약점이다.
