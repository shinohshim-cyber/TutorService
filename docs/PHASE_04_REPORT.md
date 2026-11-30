# 4단계 AI 기본 채팅 결과

기준일2026-11-30(Asia/Seoul). [TUT-7](https://gad03302.atlassian.net/browse/TUT-7), WBS04.01~04.06/TUT-47~52. 작업 브랜치 `feature/TUT-47-ai-basic-chat`, PR base develop. 필수 CI·병합 후 Jira를 완료 처리하며 실제 원격 근거는 해당 PR과 Jira에 연결한다. Java21을 유지하고5단계 비동기 응답·취소·스트리밍과6단계 이후 기억/RAG는 이번 범위에 포함하지 않는다.

## 구현 결과

- 학생 전용 AI 세션/thread 서버 발급, 본인 목록·상태·cursor 원본 이력, OPEN 신규 질문 및 CLOSED 이력/진행 중 결과 수락.
- 동기 `POST /ai/sessions/{id}/turns` 개발 검증 경로. 질문·turn·요청 Outbox를 원자 저장한 뒤 잠금 없이 내부 AI를 호출한다. 사용자→세션 잠금,120초 lease와 단조 fence, 요청 hash/unique 키, 최종 답변/완료 Outbox 원자 커밋으로 중복·늦은 결과를 차단한다.
- 외부 Access와 다른 키의 최대30초 HS256 서비스 JWT(iss/aud/sub/scope/jti/iat/nbf/exp/bodyHash), 내부 FastAPI 인증·입력/출력 제한 및 일반화된 오류. Python에는 원본 AI/일반 채팅 읽기 권한을 주지 않는다.
- LangGraph 입력→생성→출력 검증과 LangChain ChatOllama. 서버가 검증한 같은 AI 세션의 완료 문답 최대2쌍/600바이트만 전달하며 도구·Checkpointer·기억/RAG·일반 채팅은 연결하지 않는다. 모델 digest 검사, 프로세스당 생성1개,90초 timeout·빈/과대 출력 거절을 적용한다.
- 학생용 React 새 상담·질문/대기·실패/같은 키 재시도·원본 이력/페이지·종료 화면. 선생님은 화면/API에서 거절한다. 답변은 HTML 실행 없이 텍스트로 표시한다.
- Nginx 내부 DNS 재조회와105초 응답 대기로 컨테이너 재생성 및 동기 개발 요청을 지원한다. 공개 포트는 기존 loopback Spring/React만 유지한다.

## 변경 파일

| 영역 | 주요 파일 |
| --- | --- |
| Spring AI 모듈 | backend/src/main/java/com/tutorservice/aichat/{entity,dto,repository,service,web}/: 세션·turn·DTO·DB·Agent gateway·학생 API |
| DB/보안 | backend/src/main/resources/db/migration/V4__ai_basic_chat.sql, identity/security/SecurityConfig.java |
| Python | ai-service/app/tutor.py, main.py, requirements.in 및 prod/dev 해시 lock |
| UI | frontend/src/AiPanel.tsx, main.tsx, style.css, nginx.conf |
| 환경 | infra/compose.yml, scripts/Initialize-Environment.ps1, .env.example: 별도 서비스 키·모델 경로·tracing 비활성화 |
| 테스트/CI | AiPolicyTest.java, tests/conftest.py·test_tutor.py, scripts/verify-ai.py·fixtures/ollama_stub.py·verify-environment.py, .github/workflows/environment.yml |
| 문서 | AI_BASIC_DESIGN·API_SPEC·DATABASE·AI_AGENT_DESIGN·ARCHITECTURE·SECURITY·LOCAL_SETUP·TASKS·TEST_PLAN·README·AGENTS 및 본 보고 |

## 검증 근거

Java21 Gradle build/JUnit7개(기존6+AI 바이트/정규화/출력 정책1), Python pytest13개가 통과했다. Python은 LangGraph 흐름, 서비스 JWT 거절, payload/오류 비노출, 모델 실패/timeout/빈 출력, 동시 생성1개 및 digest 불일치를 검증한다. frontend typecheck/Vite와 Linux 컨테이너 빌드도 통과했다.

`python scripts/verify-ai.py`는 실제 PG/Redis/Spring/FastAPI와 컨테이너 loopback 가상 Ollama를 연결해 학생·thread 범위, 질문/turn/Outbox rollback, 원본/답변 멱등·cursor, 모델 오류/빈 출력/timeout, 같은 thread 중복 요청, CLOSED 진행 중 결과, 서비스 복구 후 같은 키 재시도, 만료 lease/새 fence의 오래된 결과 거절, 탈퇴 경합·로그 비노출을 통과했다. 가상 서비스 환경은 finally에서 원복하며 테스트 소유 UUID·임시 trigger/function만 정리한다. 이 결과를 실제 모델 품질로 계산하지 않는다.

기존 `verify-environment.py`, `verify-auth.py`, `verify-chat.py`도 순서대로 통과했다. 7서비스·비공개 포트·실제 PG/Redis/Neo4j 및 재시작 후 Flyway1/2/3/4 각1건, 인증/Refresh/CSRF·Redis 장애와 일반 채팅10그룹을 확인했다. Chrome의 학생·선생님 별도 컨텍스트에서 실제 AI 답변·실패/같은 키 재시도·이력·종료, 교사 화면 제외, JS 오류0·Web Storage 미사용·1440/390px 화면을 검증했다. 최신 텍스트 수식·모바일 제목/버튼 보완 후 같은 브라우저 검증을 다시 통과했다. 가상 계정·자격정보 파일은 정리했다. Git 대상142개 파일의 로컬 비밀정보9개 미포함, Markdown23개의 UTF-8/링크/코드블록과 diff check를 확인했다.

## 실제 모델 평가

Ollama0.40.18, gemma4:e2b, digest `b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2`, Q4_K_M. CPU Intel Core i7-4770 4코어/8논리, RAM약15.9GiB, GPU Intel HD4600 환경에서 CPU 실행(size_vram=0)을 확인했다. 실제 API ps의 context_length4096, 적재 size1,083,032,206바이트(약1.01GiB)를 확인했다. 이 size는 Ollama 보고값이며 전체 OS/컨테이너 RAM 합계나 peak RSS가 아니다.

한국어 분수 가상 질의의 첫 실행은 힌트만 반환해 최종 결과 수용 기준을 충족하지 못했다. 질문과 튜터 안내를 명확히 보완한 뒤 풀이와3/4 결과를 확인했다. 최종 텍스트 수식 안내를 적용한 전체 REST 지연은11.203초, 답변288바이트였으며 일반 텍스트로 통분·덧셈·최종 기약분수를 설명했다. 이는 표본1개·개발 PC 측정으로 p95/SLA/학습효과를 보장하지 않는다. 생성 동시성1은 실제 서비스의 즉시 거절 경로와 결정적 제어 테스트로 확인했으며 여러 사용자의 부하 용량 평가는12단계다.

## 제약과 다음 작업

4단계 AI Outbox는 DB에 기록만 하고 실시간 relay는 수행하지 않는다. 원본은 커밋 후 REST/이력으로 전달한다. 자동 작업 재개·Redis 큐·job 상태 API·취소/세션 삭제·preview/final·DLQ·운영 재처리는5단계에서 추가한다. 프로세스 장애는 lease 만료 후 명시적 재시도로 복구한다. 기억/요약·정확한 모델별 토큰 예산·RAG는6단계 이후다.

원본·백업 물리 보관/삭제·다중 replica·운영 TLS/키 Rotation·50명 부하·전체 접근성/통합 UI와 장기 학습효과는 미검증이다. 모형의 산술 가상 질의 성공을 모든 과목 정확성으로 확대하지 않는다. 사용자 확인 후5단계 AI 비동기 응답 처리로 진행한다.
