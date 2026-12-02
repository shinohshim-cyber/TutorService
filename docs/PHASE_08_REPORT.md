# 8단계 AI 장기 기억 작업 보고

2026-12-02, Java21, TUT-11/WBS08.01~08.07/TUT-73~79. 구현 계약은 [LONG_MEMORY_DESIGN](LONG_MEMORY_DESIGN.md)이다. 7단계는 [PR #8](https://github.com/shinohshim-cyber/TutorService/pull/8)에서 완료했다.

## 구현 내용

Flyway V9의 기억·출처·revision·학생 epoch·suppression·변경 hash·작업 staging/ref를 추가했다. 별도 내부 JWT의 memory-worker가 압축/종료 예약을4개 원문씩 처리한다. LangGraph extractive-v1은 학생의 명시 문장만 후보로 만들고 서버는 실제 성공한 AI USER 원문/학생/세대/lease/fence/epoch를 재검증해 원자 게시한다. 일반 채팅·민감정보·모델의 근거 없는 추론은 제외한다.

동일 유형/fingerprint는 새 출처만 병합하며 같은 slot의 상충 값은 모두 확인 필요 상태로 검색에서 제외한다. 직접 수정 값이 자동 추출보다 우선한다. 학생 본인 목록/페이지·수정/삭제 API와 화면에서 기한·출처 수·충돌을 확인한다. 수정/삭제는 revision을 확인하고 기존 원문/값의 재추출을 차단한다. 모든 상담 head와 실행 중 답변/추출을 무효화하며 대기 작업은 새 epoch에서 시작한다.

학습 목표/진도180일, 선호365일, 취약 개념90일은 원문 작성 시점을 기준으로 한다. 조회·동일 출처 재전송은 수명을 늘리지 않는다. 어휘 관련성/나이 감쇠·신뢰도를 적용해 최대3개를 인용 자료로 넣고 토큰 예산을 넘으면 기억부터 줄인다. 세션 삭제/reset은 해당 출처를 제거하고 복수 근거·수명을 재평가한다. 만료·탈퇴는 즉시 검색/최종 저장을 차단한 뒤 본문을 정리한다.

## 변경 파일

- Backend: memory 패키지(정책/DTO/Repository/Service/Controller/Pump), AiJobRepository·AiJobsService·AiService·WorkerSecurity, V9 migration, MemoryPolicyTest.
- AI: extractor.py·memory_worker.py, context.py·memory.py·tutor.py·worker.py와 test_extractor.py.
- UI: MemoryPanel.tsx, AiPanel.tsx·style.css.
- 환경/검증: Compose의 memory-worker, Initialize-Environment.ps1·.env.example, verify-long-memory.py·기존 검증의 워커 격리/V9, CI.
- 문서: AGENTS·README·TASKS·API_SPEC·DATABASE·ARCHITECTURE·AI_AGENT_DESIGN·MEMORY_POLICY·CONTEXT_ENGINEERING·SECURITY·LOCAL_SETUP·TEST_PLAN 및 본 설계/보고.

## 검증

Java21 Gradle build/JUnit11개, Python pytest46개, frontend typecheck/production build가 통과했다. 실제 `verify-long-memory.py`5그룹도 통과했다. 원문4개 초과 paging/동일 기억6개 출처 병합·민감정보 제외·학생 범위·원자 rollback·수정/삭제/재추출 억제·모든 head/실행 무효화·직접 stale saver·충돌 해결·cursor·실제 동시 삭제 barrier·만료/탈퇴 정리를 확인했다. 상세는 [TEST_PLAN](TEST_PLAN.md)을 따른다. 브라우저·필수 CI 및 병합 결과는 검증 종료 후 아래에 기록한다. 실패·미실행 항목은 완료로 간주하지 않는다.

브라우저 검증 PASS: 실제 학생 상담 종료→기억 추출→목록→수정→reload 유지→삭제, 교사 화면 제외,1440px/390px·가로 넘침 없음, page error/브라우저 storage 토큰 없음. 데스크톱/모바일 스크린샷을 직접 확인했다. private Ollama protocol fixture는 화면/비동기 동작 검증이며 실제 모델 성능과 구분한다.

환경 검증 PASS:9개 healthy·내부 포트 비공개·DB 역할/pgvector·Redis JSON/Query·Neo4j, Spring 재시작 후 Flyway1~9 각1건. 소스191파일/실제 로컬 비밀11개 유출 없음, Markdown31개 UTF-8/상대 링크/코드블록·diff check·브라우저 가상 자격정보 제거를 확인했다.

실제 Ollama PASS: 고정 gemma4:e2b에서 다른 상담의 실제 검색 기억/job_refs를 포함해 분수 질문에3/4 답변·승인 head 저장.67.44초,265 UTF-8바이트, 실제 prompt207/출력98/추정938≤입력2560·num_ctx4096·thinking=false. CPU 표본1개이며 SLA/학습효과 검증은 아니다. 원본/기억 본문은 로그로 출력하지 않았다.

원격 필수 CI `build-and-integration`은 기존 인증·일반 채팅·AI 비동기·단기 기억·Context 및 신규 장기 기억을 함께 실행한다. 그 성공과 develop 병합의 최종 근거는 연결된 PR/Jira에 기록하며 확인 전에는 완료 처리하지 않는다.

## 제약과 다음 작업

초기 추출은 규칙 기반 원문 인용이며 의미 재작성·진단·학습효과 평가는 포함하지 않는다. 제한된 학습 어휘/표현 밖 진술은 누락될 수 있다. 초기200개 상한·직렬 DB 관문·worker1개이며 운영 규모/다중 인스턴스/백업의 물리 삭제·부하 검증은12단계다. 모델의 실제 지연 수치는 표본이며 SLA가 아니다. 다음9단계는 학습 자료 전처리·청킹/임베딩·pgvector 검색과 학생별 범위를 구현한다. 현재 단계 종료 후 사용자 확인을 받고 진행한다.
