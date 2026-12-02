# 7단계 Context Engineering 결과

2026-12-02(Asia/Seoul), TUT-10/WBS07.01~07.05/TUT-68~72. 브랜치 feature/TUT-68-context-engineering, base develop. Java21을 유지한다. 필수 CI/최종 develop 병합 근거는 PR/Jira에 연결한 뒤 완료 처리한다.

## 구현 결과

- 고정 gemma4:e2b digest와 모델 context_length, 실제 num_ctx4096을 확인한다. 출력 reserve1024/실제 생성256·thinking=false·여유512를 제외한 입력 budget2560을 적용한다. UTF-8/framing 보수 추정은 정확한 tokenizer 수치와 구분하며 실제 prompt/eval usage를 검증한다. 공급자 truncate/shift를 명시적으로 끈다.
- 현재 질문·고정 system 규칙을 우선한다. 신규 질문1,600 UTF-8바이트 초과는413으로 나누어 입력하도록 안내하고 기존 멱등 키는 보존한다. 저장은 최근 최대5문답/10메시지, 입력은 현재 질문을 포함10개 이하이며 완전한 문답 단위로 줄인다.
- 추정4,000 또는 더 작은 실제 입력 budget/최근 window 초과에서 extractive-v1 Rolling Summary를 갱신한다. 학생의 목표·정정·미해결 인용을 우선하고 AI의 추론이 이를 덮어쓰지 않게 한다. 출처/범위·revision·lineage hash를 유지하고 요약을 system 지침으로 합치지 않는다. 긴 핵심 인용을 충실히 담을 수 없으면 이전 승인 요약과 제한 window로 fallback한다.
- 답변/승인 head와 같은 DB 트랜잭션에서만 압축·정정·fallback 이벤트와 추출 예약을 기록한다. 중복 result는 이벤트/예약을 다시 만들지 않는다. 예약은 RESERVED이며 장기 기억 추출/게시 실행은8단계다.
- 명시 정정 접두사와 본인 context DELETE는 세대/fence 증가·비종료 작업 취소·head/예약 무효화를 원자 처리한다. 정정 답변이 취소/실패해도 예전 요약을 되살리지 않는다. 원본 메시지는 보존한다. 세션 삭제/탈퇴도 파생 이벤트를 무효화한다.

## 변경 파일

| 영역 | 주요 경로 |
| --- | --- |
| AI | app/context.py·ollama_transport.py, tutor.py·worker.py·memory.py·main.py |
| Backend | ContextLimits, AiJobsService·AiGateway·AiJobRepository·AiJobsController·JobDtos |
| DB | V8__context_engineering.sql: context events/추출 예약, 기존 guard에 서버 jobSeq 추가 |
| 검증 | tests/test_context.py·test_worker.py, ContextLimitsTest, verify-context.py·verify-ai-async.py·verify-environment.py, private Ollama fixture, 필수 CI |
| 문서 | AGENTS·README·TASKS·CONTEXT_IMPLEMENTATION·CONTEXT_ENGINEERING·AI_AGENT·MEMORY_POLICY·DATABASE·API_SPEC·SECURITY·LOCAL_SETUP·TEST_PLAN 및 본 보고 |

## 실제 검증

Python38개와 Java21 Gradle/JUnit9개가 통과했다. 한국어/이모지 UTF-8 추정·runtime/model/output/thinking/safety·4,000 기준/작은 profile·초장문·10개/문답 쌍·목표/미해결/정정의 원문 충실도와 revision·summary fallback·실제 usage 초과·provider 비절단 요청·미지원 tool/불완전 메시지 거절을 포함한다. Java는 질문 UTF-8 경계와 명시 정정 접두사를 검증한다.

실제 PG/Redis/Saver/worker에서 verify-context.py5그룹을 통과했다. 후보 압축의 비공개·결과 Outbox 실패 시 이벤트/예약/답변 rollback·동일 결과 재제출의 멱등, summary/출처와 최근 window, 정정·context reset/학생 범위·원본 보존, 결과/reset barrier와 직접 stale saver, 세션 삭제/긴 인용 fallback·예약 무효화, actual worker의 provider 사용량 초과 시 무저장·첫 attempt FAILED를 확인했다. 최종 회귀/실제 모델·원격 CI 결과는 TEST_PLAN/Jira 최신 기록을 따른다.

최종 로컬 회귀에서 비동기 AI9그룹과 단기 기억8그룹, 환경8서비스/비공개 포트·DB 역할/pgvector·독립 Redis JSON/Query·Neo4j·Spring 재시작 Flyway1~8 각1건을 확인했다. 실제 고정 Ollama는 한국어 분수 풀이3/4·답변334바이트·승인 head 저장을 통과했다. enqueue부터 관측41.5초/attempt1, 실제 prompt153·출력132, 보수 추정697/입력 budget2560/num_ctx4096·thinking=false였다. 표본1개로 성능 SLA를 의미하지 않는다. 소스176파일에 실제 비밀정보10개 원문 없음·Markdown29개 UTF-8/상대 링크/코드블록·diff 검증과 가상 자격정보 정리를 확인했다. 기존 frontend/인증/일반 채팅은 원격 필수 CI에서 함께 확인한다.

## 제약과 다음 작업

요약은 카테고리별 최신 원문 인용 위주인 초기 추출형이며 일반 자연어의 모든 모순·의미를 자동 판정하지 않는다. 명시 정정은 문서의 접두사를 사용한다. 예산상 prompt에서 일부 인용을 제외할 수 있지만 승인 summary/출처는 유지한다.6단계 legacy checkpoint 참조는 새 job 출처와 구분하며8단계 추출에서 원본 검증 없이 확정 기억으로 사용하지 않는다.

RAG/장기 기억 검색·도구 호출은 아직 없으며 관련 budget의 실제 통합은 해당 단계에서 검증한다. 현재 tool 메시지는 거절하여 불완전한 쌍을 전달하지 않는다. 신규 모델/실행 profile·운영 부하/다중 Spring·전체 백업/재해 복구는 미검증이다. 실제 모델 단일 CPU 표본은 SLA/p95·학습효과를 의미하지 않는다. 실제 학생 데이터는 사용하지 않았다.

다음은 사용자 확인 후8단계 AI 장기 기억이다. 승인된 source/압축 예약의 추출·통합·조회/정정·epoch/suppression·유형별 보관·감쇠/만료/삭제 전파와 현재 무효화 관문을 연결한다. Vector RAG/GraphRAG는9~10단계다.
