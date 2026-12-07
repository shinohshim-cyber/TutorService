# 단계별 구현 계획 및 현재 상태

2026-12-07 승인된 [AI3개 권한 제한](AI_RUNTIME_HARDENING.md) 실제 적용: 기존 Bookworm image/volume 유지, ALL drop/NNP 명시와 PID1/exec/child의 NNP1·cap0·root/raw socket 거절·tmpfs 쓰기 PASS.9개 실제 AI 통합 명령 및 최종9healthy·비AI6개 ID 보존 PASS. 보안44시험·공개10입력/참조 검증을 수행하며 최신 필수 CI는 PR16/Jira에 기록한다. CVE 수정·실제 AI 부하·백업 복원·Trixie 채택·12단계 완료로 확대하지 않는다.

2026-12-07 승인된 [후보 High 수정판·실행 영향 검토](AI_CANDIDATE_HIGH_REVIEW.md): raw62/16CVE 전체 수집 완료, 별도 수정 검증1/공급자 미수정61, 보안 실패 유지. 서명 APT21개 설치=후보 버전·38개 보안 단위시험 PASS. 실제 이미지/Compose/서비스는 변경하지 않았다. 다음은 발견된 AI3개 서비스의 cap_drop/no-new-privileges 명시와 실제 통합 검증이며61개 미수정을 자동 면제하지 않는다. 최신 CI는 PR16/Jira에서 확인한다.

2026-12-07 후속 승인: [격리 AI 후보 실제 통합](AI_CANDIDATE_INTEGRATION.md)의9명령792.844초와 원래9서비스 ID/healthy 복구 PASS. Linux125·격리9·보안 거절31시험 PASS. production runtime 비교는 High91/Critical4→High62/Critical0으로 보안 차단이 남아 있다. 제품 AI·기존 데이터 유지, 실제 모델 부하·운영 이전/백업 복원 미실행이며 최신 CI는 PR16/Jira에서 확인한다.

2026-12-07 사용자 승인으로 [TUT-99 보안 후속 검증](SECURITY_FOLLOWUP_20261207.md)을 진행한다. TUT-106 c72835c의 필수 Linux CI 성공/체크 이후 최신 실행 이미지의 SBOM과 공급자 근거를 재검증한다. 도구/DB 오류·누락된 로컬 이미지·만료된 근거는 fail-closed로 기록하며 기존 데이터를 유지한다. 선행 PR13/14/15 병합과 TUT-99 완료는 아직 허용하지 않는다.

2026-12-04 사용자 승인으로 [TUT-106 AI MVC 역할 분리](AI_MVC_REFACTOR.md)를 진행한다. FastAPI Router/Schema/Service/Repository와 설정·수명주기를 정리하고 기존 import·API/JWT·기억/Graph 일관성·실제 회귀/최신 CI를 검증한다. 선행 PR14 미병합 상태를 명시하며 보안/부하/복원은 미완료로 유지한다.

2026-12-04 사용자 요청으로 [TUT-105 MVC 1차 개선](MVC_REFACTOR.md)을 우선한다. 채팅/AI 이력/접속 상태 응답 DTO와 학습 분석/공개 Graph 응답의 명시적 타입·계층 의존성을 정리한다. 전체 프로젝트를 전환하지 않고 API 계약·기능 회귀/최신 CI로 검증한다. 보안 잔여481건과 AI 부하·백업/삭제 복원은 미완료로 유지한다.

2026-12-04 후속 TUT-99: Bookworm glibc/SQLite 공급자 미수정 상태를 재확인하고, backend의 미사용 curl/libcurl 및 PG 실행에 필요 없는 GPG/SQLite 제거를 진행한다. [실행 이미지 최소화 계약](SECURITY_ASSESSMENT.md)과 [실제 보고](PHASE_12_REPORT.md)를 따르며 AI Python SQLite는 유지한다. native 파일 동등성·기능 회귀·새 전체 SBOM/판정·최신 CI를 확인한다. 남은 보안 차단을 이유 없이 예외 처리하지 않는다.

2026-12-04 추가 작업: backend Java21 이미지의 Ubuntu OpenSSL 수정판과 Neo4j5.26의 불필요한 개발 헤더 제거를 적용했다. 공식 Debian Tracker/Canonical OVAL·USN과 이미지 파일 무결성을 연결하는 별도 판정기·거절 시험을 추가한다. [판정 계약](SECURITY_ASSESSMENT.md)과 [12단계 보고](PHASE_12_REPORT.md)에 실제 결과를 기록한다. TUT-99는 진행 중이며 남은 Critical/High·부하/복원 검증을 완료로 표시하지 않는다.

2026-12-04: 사용자의 재개 요청으로 TUT-99 보안 패치·재검사를 진행한다. Tomcat/이미지·TypeScript compiler·정확한 OS 패키지/gosu 빌드 입력과 스캐너 inventory/필터·DB 검증을 보완했다. [패치/판정 기록](SECURITY_REMEDIATION.md)에 실제 검증과 남은 차단을 기록한다. 기능 CI 성공으로 원본 High/Critical 게이트를 대체하지 않으며 PR13은 초안으로 유지한다.

2026-12-03: 11단계 PR12/develop45aec11·TUT-14/TUT-92~96 완료 후 사용자가12단계 WBS12.01~12.08(TUT-97~104)을 승인했다. `feature/TUT-97-system-verification`에서 [검증 계약](FINAL_VERIFICATION_PLAN.md)을 따른다. 운영 범위는 사용자 확인된 개발·검증 전용/가상 데이터이며 [정책](PRIVACY_POLICY.md)과 [진행 기록](PHASE_12_REPORT.md)을 유지한다. 회귀·부하·취약점·삭제/백업 복원·최종 문서·CI/병합이 모두 충족되기 전 TUT-104를 완료하지 않는다.

2026-12-03: 사용자가11단계 통합 UI/학습 분석 WBS11.01~11.05(TUT-92~96)을 승인했다. TUT-14/`feature/TUT-92-integrated-workspace`에서 [통합 UI 계약](INTEGRATED_UI_IMPLEMENTATION.md)에 따라 역할/메뉴·상태/재시도/오프라인·개인 분석/근거·접근성/반응형과 실제 E2E를 구현·검증한다. 필수 CI/develop 병합 확인 전에는 완료 처리하지 않으며12단계 운영 통합/보안 검증은 후속 사용자 확인 후 진행한다.

2026-12-03: 사용자가10단계 GraphRAG WBS10.01~10.06(TUT-86~91)을 승인했다. `feature/TUT-86-graph-rag`에서 TUT-13 범위를 구현·검증한다. [구현 계약](GRAPH_RAG_IMPLEMENTATION.md)에 따라 스키마/개념·관찰·혼합 검색·삭제와 장애 검증을 수행하며 필수 CI·develop 병합 전에는 완료로 기록하지 않는다. 다음11단계는 별도 사용자 확인 후 진행한다.

이전9단계 착수 기록(2026-12-02): 8단계 AI 장기 기억 [PR #9](https://github.com/shinohshim-cyber/TutorService/pull/9)를 develop에 병합했다(71886fa). 사용자가 승인한 **9단계 Vector RAG WBS09.01~09.06(TUT-80~85)**을 `feature/TUT-80-vector-rag`에서 구현·검증한다. 에픽은 [TUT-12](https://gad03302.atlassian.net/browse/TUT-12)이다. 필수 CI·develop 병합 후 완료 처리하며 GraphRAG는 후속 단계다. [9단계 보고](PHASE_09_REPORT.md)를 따른다.

별도 협업 설정 작업은 [TUT-1](https://gad03302.atlassian.net/browse/TUT-1)에서 관리한다. GitHub 기본 브랜치 develop 및 보호 ruleset을 확인했으며 1인 개발에 맞게 필수 타인 승인 0명, PR 경유·리뷰 대화 해결·강제 push/삭제 차단을 적용했다. Jira 흐름은 `할 일 → 진행 중 → 체크 → 완료`이며 CONTRIBUTING.md와 PR 템플릿으로 작업·검증·병합 절차를 정의한다. 이 협업 설정은 애플리케이션 1단계 완료를 의미하지 않는다.

## 실행 계획

| 단계 | 산출물/구현 | 완료 게이트 | 선행·주요 문제 |
| --- | --- | --- | --- |
| 1 공통 환경 | 구성·로컬 검증 완료: Docker·JDK21·세 서비스 골격·Compose·Flyway·CI·lock/digest | typecheck/build·Python2개·7개 healthy·DB/Redis/Neo4j·재기동 검증 통과 | 최종 원격 CI·병합 이력은 TUT-2 및 PR 확인 |
| 2 회원·인증 | users/roles/초대 관계, BCrypt, JWT, Redis refresh rotation, 회원 API | role 상승 차단, refresh 경합/replay/family 폐기, 탈퇴·인가 테스트 | 1 완료, 선생님 검증·초대 bootstrap 방안 |
| 3 일반 채팅 | rooms/messages/read, WS, presence/알림, Outbox relay, cursor | DB 저장 후 전달, 중복·rollback·오프라인·읽음·WS 인가 통과 | 2, 단일 Spring replica 기준 |
| 4 AI 기본 | 학생 session/thread, LangGraph+Ollama, 원본 이력·내부 API, 최소 학습 상담 | 한국어 가상 질의 성공, scope·모델 오류·timeout 검증 | 3, 생성 모델 평가. 동기 실행은 개발 검증용으로 한정 |
| 5 AI 비동기 | jobs/outbox/Streams worker, seq/lease/fence, 취소·close/delete, preview/final | crash/reclaim/retry/DLQ·순서·취소 경합·세션 종료 저장·삭제 거절 통과 | 4, DB 상태·fence 권위 확립 |
| 6 단기 기억 | Async Redis Saver, namespace adapter, context head, pin/TTL/cleanup | 재시작·재개·24h 기준·활성 pin·stale 쓰기 및 삭제 후 부활 차단 | 5, Redis JSON/Query·라이브러리 쓰기 경로 검증 |
| 7 Context | rolling summary/window/토큰 예산·압축 이벤트 | 4,000 기준·최근10개·초장문·작은 num_ctx·요약 실패 테스트 | 6, 모델별 tokenizer 정확도 |
| 8 장기 기억 | 추출/통합/조회/정정·epoch·suppression·감쇠·만료·삭제 전파 | 유형 TTL·본인 범위·출처·정정 우선·재추출/재생성 차단 | 7, 개인정보·보관 검토 |
| 9 Vector RAG | 수집·정제·chunk·embedding·pgvector·인용·자료 ACL | 임베딩 차원/버전·filtered recall·삭제·검색 실패 및 누출 테스트 | 8, 자료 사용 권한·한국어 fixture |
| 10 GraphRAG | 개념·선행 관계·개인 observation·Neo4j 투영·결합 검색 | traversal scope·projection 지연·삭제 전파·vector 대비 평가 | 9, Cypher template·서버/driver 조합 |
| 11 통합 UI·분석 | 역할별 화면·작업 상태·읽음·기억 관리·근거/취약점 | Playwright 핵심 여정·접근성·재접속·권한 UI | 각 단계의 최소 UI를 최종 통합 |
| 12 통합·보안 | 장애 주입·동시성·권한·성능·백업 복구·SBOM·운영 문서 | TEST_PLAN 필수 항목 통과·미해결 위험 승인/해소 | 1~11, 실제 데이터 운영 전 정책 확정 |

## 설계 결정 초안

| 항목 | 초기 제안 | 재검토 시점 |
| --- | --- | --- |
| Spring baseline | Boot4.0.10 + JDK21 + Gradle8.14.3, BOM·lock·SHA256 | 1단계 Windows/Linux 빌드 검증 |
| 모델 | 현재 설치 gemma4:e2b/bge-m3 우선 평가 | 4·9단계 품질·메모리 측정 |
| 순서 보장 | DB seq + lease + monotonic fence | 5단계 장애·동시성 시험 |
| checkpoint | attempt 격리 + accepted head + write guard | 6단계 library API 검증 |
| 전달 | DB Outbox + at-least-once + unique | 3·5단계 중복·장애 시험 |
| 원본 보관 | 미확정, 장기 기억 90~365일과 별개 | 실제 데이터 운영 전 |
| 역할·관계 bootstrap | 승인된 선생님 초대 + 학생 수락 | 2단계 시작 전 구체화 |

## 1단계 구현 범위 및 검증

JDK21·로컬 Docker Desktop을 준비하고 버전·의존성을 고정했으며 최소 3개 서비스 골격·Compose·Flyway baseline·환경 검증·CI를 구성했다. 로컬 전체 통합 검증이 통과했다. 실행 명령과 제약은 LOCAL_SETUP.md를 따른다. 회원·채팅 기능은 아직 구현하지 않았다. PR의 실제 CI 성공과 develop 병합을 확인한 뒤 Jira를 완료 처리한다.

## 2단계 구현 및 로컬 검증

사용자는 1단계 완료 후 2단계 진행을 확인했다. 브랜치 `feature/TUT-29-member-authentication`, 에픽 TUT-5, WBS02.01~02.08/TUT-29~36에서 진행한다. 학생/검증된 선생님 가입, 프로필·탈퇴, JWT와 Redis HMAC Refresh 원자 Rotation/replay 폐기, CSRF/Origin/속도·입력 제한, 담당 관계 초대·수락·해제, React 인증 화면을 구현했다. 검증 결과는 TEST_PLAN의2단계 기록을 따른다. 원격 CI 통과 및 develop 병합 후 Jira를 완료로 처리한다. 채팅·WS는 포함하지 않는다.

2단계는 PR #3의 필수 CI 성공 및 develop 병합(73ae712)으로 완료했다.

## 3단계 일반 채팅

방·메시지·읽음 V3 migration, 인증 주체 기반 REST/STOMP, PostgreSQL Outbox와 Redis Streams, cursor 복구, presence·알림 및 최소 React 화면을 구현했다. 실제 DB/Redis/WS의 중복·동시성·rollback·게시 장애·pending 재시작·토큰 만료/관계 회수·로그 및 AI 분리 검증을 수행한다. [CHAT_IMPLEMENTATION](CHAT_IMPLEMENTATION.md), [PHASE_03_REPORT](PHASE_03_REPORT.md), [TEST_PLAN](TEST_PLAN.md)에 계약·결과를 기록한다. 필수 CI와 develop 병합 전에는 완료 처리하지 않는다.

다음은 4단계 AI 기본 채팅이다. 학생 전용 session/thread와 내부 FastAPI/LangGraph/Ollama 경로, 원본 이력·권한·timeout 및 최소 상담 UI를 사용자 확인 후 진행한다. 비동기 작업·취소/직렬화는5단계, 기억/RAG는6단계 이후다.

## 4단계 AI 기본 채팅

3단계 완료 보고 후 사용자 승인을 받았다. 학생 소유 세션/thread·동기 turns·DB lease/fence·멱등 원본/요청·완료 Outbox와 내부 JWT, LangGraph/ChatOllama 및 최소 화면을 구현한다. [AI_BASIC_DESIGN](AI_BASIC_DESIGN.md)을 코드 전에 작성했고 실제 결과는 [PHASE_04_REPORT](PHASE_04_REPORT.md)와 TEST_PLAN에 기록한다. 가상 모델 CI와 실제 Ollama 한국어 질의·설정/자원 측정을 구분한다.

다음은5단계 AI 비동기 응답 처리다. Redis Streams worker·jobs seq/lease/fence·취소/삭제·preview/final·재시도/DLQ를 사용자 확인 후 구현한다. 4단계 동기 검증 경로를 운영 비동기 완료로 해석하지 않는다.

## 5단계 AI 비동기 응답

4단계 완료 후 승인받았다. [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)을 코드 전에 작성하고 질문/작업/Outbox 원자 등록, 별도 worker JWT·Streams/PEL·DB 직렬화·조건부 결과, 상태/취소/종료/삭제·tombstone/cleanup, preview/final·UI, reconciliation/DLQ·metrics를 구현했다. [PHASE_05_REPORT](PHASE_05_REPORT.md)와 TEST_PLAN에 실제 경합·장애·모델/UI 및 회귀 결과를 기록한다. 초기 worker1/Spring1이며 운영 부하·백업은 이번 완료 범위가 아니다.

다음은6단계 단기 기억이다. LangGraph Redis Checkpointer, 실행 namespace와 accepted head, 완료+24h TTL/활성 pin·정리, 오래된 writer와 삭제 후 재생성 차단을 사용자 확인 후 진행한다. Context Engineering은7단계, 장기 기억/RAG는8~10단계다.

## 단계 보고 양식

7단계는 [CONTEXT_IMPLEMENTATION](CONTEXT_IMPLEMENTATION.md)에 따라 구현하며 [PHASE_07_REPORT](PHASE_07_REPORT.md)/TEST_PLAN에 실제 예산·압축·원자성·무효화/실패·모델/회귀를 기록한다. 다음8단계 장기 기억의 실제 추출/epoch/suppression·보관/삭제 전파는 사용자 확인 후 진행한다.

6단계는 [SHORT_MEMORY_DESIGN](SHORT_MEMORY_DESIGN.md)에 따라 구현하고 [PHASE_06_REPORT](PHASE_06_REPORT.md)와 TEST_PLAN에 실제 결과를 기록한다. 승인 head·실행 격리·24h/active pin·취소/삭제·복원·직접 stale saver와 경합을 검증한다. 다음7단계 Context Engineering은 사용자 확인 후 진행한다.

1. 구현 내용과 충족 요구사항 ID
2. 추가/변경 파일 목록
3. 실제 실행한 검증 명령, 환경, 통과/실패/미실행 결과
4. 미해결 문제·제약과 사용자 판단이 필요한 항목
5. 다음 단계의 구체적인 작업과 완료 기준

## 현재 검증 기록

- 디렉터리: 초기 항목 0개. 기존 파일 손상 없음.
- 도구: JDK21 컴파일·실행, Gradle8.14.3 Wrapper, Docker Desktop4.100.1/Engine29.9.3/Compose5.7.1 및 hello-world 통과. 기존 Ubuntu24.04/WSL2와 하드웨어 조회 완료. Docker 가상 디스크는 D 드라이브에 생성됐다.
- 의존성: npm lock, Python prod/dev SHA256 lock, Gradle BOM/lock/verification metadata, 이미지8종 digest 및 CI Actions SHA를 고정하고 빌드·기동 검증했다.
- 문서: 필수 14개와 실제 14개 일치, UTF-8·빈 파일·제목·코드 블록·로컬 상대 링크 자동 점검 통과(exit 0). 정책·상태 전이·삭제·scope·잠금 순서의 문서 교차 검토 완료. TEST_PLAN에 검증 범위를 기록했다.
- 로컬 검증: 초기1단계 이후 회원·인증과 일반 채팅 검증을 추가했다. 최신 단계별 실제 실행 결과는 TEST_PLAN과 PHASE_03_REPORT를 따른다. AI Agent·기억/RAG·부하·운영 복구 검증은 후속 단계다.
