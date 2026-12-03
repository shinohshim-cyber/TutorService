# 9단계 Vector RAG 작업 보고

2026-12-02, Java21, TUT-12/WBS09.01~09.06/TUT-80~85. [VECTOR_RAG_IMPLEMENTATION](VECTOR_RAG_IMPLEMENTATION.md)을 코드 전에 작성했다. 8단계는 [PR #9](https://github.com/shinohshim-cyber/TutorService/pull/9)로 develop에 병합했다.

## 구현 내용

학생 본인 TXT/PDF 자료와 소유자가 명시적으로 공유한 자료를 관리한다. 형식/시그니처·UTF-8·본문/페이지/청크 상한·민감정보·PDF active/encrypted 여부를 검증하고 별도 프로세스에서 제한 시간/메모리로 추출한다. PostgreSQL의 durable 상태/lease/fence와 revision으로 재시작·삭제 중 늦은 결과를 차단한다. 본문 최대500 UTF-8바이트/overlap80 청킹은 원문 페이지/절/문자 offset/hash를 보존한다.

고정 bge-m3 digest/1024차원·비절단 입력을 검증한다. pgvector exact cosine은 쿼리 단계 ACL/현재 READY revision/profile→같은 본문 hash 제거→top5 순서다. 학생별 AI 질문에서만 검색하며 인용 데이터를 토큰 예산 안에 투입한다. 서버가 노출한 자료 번호만 인용 가능하고 현재 원문을 권한 재검증 후 확인한다. 자료 삭제/권한 회수/교체·재인덱싱/탈퇴는 영향 학생 epoch·모든 head/진행 응답을 무효화한다.

자료 관리·공유/회수·수집 상태·다시 준비/교체/삭제·검색·답변 참고 자료 화면을 추가했다. 원본 대화는 별도 보관 정책이며 자료 변경으로 과거 원본 답변을 소급 수정하지 않는다. 이후 생성 문맥·검색/원문/인용 조회는 현재 권한을 적용한다. 일반 채팅 자동 수집과 공개 자료/URL 다운로드는 제공하지 않는다.

## 변경 파일

- Backend rag DTO/정책/Repository/Service/전용 scheduler/Controller/요청 제한 filter, V10 migration·RagPolicyTest.
- 기존 AiGateway·AiJobsService·AiDtos/AiRepository·SecurityConfig의 RAG/출처·최종 저장 관문.
- AI rag.py·rag_parser.py·privacy.py, context/tutor/memory/worker, test_rag.py·pypdf7.0.0 해시 lock.
- frontend DocumentPanel/AnswerSources·AiPanel·style, verify-rag.py·private embed/chat fixture·verify-environment·필수 CI.
- AGENTS·README·TASKS·RAG/DB/API/보안/Context/실행/테스트/본 보고 문서.

## 실제 검증

2026-12-03 보완: 이전 실제 모델 실행 중 Windows 메모리/페이징 부족으로 검증 프로세스와 Docker가 중단됐다. 실패 실행은 통과로 기록하지 않았고 확인한 가상 fixture만 복구·정리했다. 프로젝트 모델 호출의 공유 flock·완료/취소 후 unload를 추가하고 단위 테스트를 수행했다. Windows의 flock 테스트는 skip으로 구분하고 Linux CI/실제 컨테이너에서 교차 프로세스·종료 해제를 검증한다. 실제 모델·UI/필수 CI의 최종 결과는 아래와 PR/Jira에 기록한다. 두 모델 파일과 기존 데이터 볼륨은 유지한다.

Java21 Gradle build/JUnit13개와 frontend typecheck/production build가 통과했다. 최종 Windows pytest는62개 PASS/1개 SKIP(flock의 Linux 전용 시험)다. 자체 검토에서 이전 요약의 인용 label 제거를 보완하고 모델에 전달한 실제 메시지를 검사하는 회귀 시험을 추가했다. skip을 통과로 세지 않았다. 실제 두 컨테이너의 공유 잠금·SIGKILL 해제 시험도 PASS다. Linux pytest 전체와 기존 회귀는 필수 CI에서 별도로 실행한다.

실제 `verify-rag.py` 프로토콜 fixture 검증 PASS: TXT/PDF 실제 격리 파서·입력 제한·중복/출처/revision·SQL owner/grant·권한 회수·직접 stale saver·모델/차원 거절·원자 READY/벡터 rollback·임베딩 중 삭제·backend SIGKILL/lease 복구·주입 자료/가짜 출처 차단·탈퇴 정리를 확인했다. 임베딩/생성 프로토콜 모형의 recall 수치는 의미 품질 지표로 주장하지 않는다.

메모리 보완 후 `verify-rag.py --live` PASS: 실제 bge-m3 출력1024차원·유한 비영벡터, 실제 gemma4:e2b의 자료 기반3/4 답변/유효 [자료1]·현재 원문 인용 확인(54.45초), 공유/회수·구 revision 차단/PDF·탈퇴 정리. 작은7개 개념 질의 fixture의 actual bge-m3 recall@5=1.0, 단일 분수 답변의 근거/label 확인1/1, 관측 최대 검색4.906초다. 공급자 입력/출력/예산 검증을 유지했고 실행 후 상주 모델0을 확인했다. 이 표본은 일반화된 검색 성능·p95/SLA·학습효과 보장이 아니다. 최초 embedding 단독 표본은14 prompt tokens/7.14초였다.

브라우저 PASS: 실제 학생 UI의 업로드/수집 상태/검색·공유/회수·AI 인용/원문 보기·교체/재인덱싱/삭제/reload·교사 제외를 검증했다.1440px/390px의 자료 화면과 답변 인용 화면을 직접 확인했고 가로 넘침/page error/브라우저 storage 토큰이 없었다. 브라우저 검증은 private Ollama protocol fixture이며 위 실제 모델 품질 검증과 구분한다. 가상 계정 준비 스크립트의 초기 로그인 인자 오류를 수정하고 해당 가상 계정만 정리한 뒤 재검증했다.

환경 PASS:9개 healthy/내부 포트 비공개·pgvector/DB 역할·독립 Redis JSON/Query·Neo4j, Spring 재시작 Flyway1~10 각1건.213소스파일에 실제 로컬 비밀11개 원문 없음, Markdown33개 UTF-8/상대 링크/코드블록·diff check·브라우저 가상 자격정보 정리를 확인했다.

원격 필수 `build-and-integration`은 기존 인증/일반 채팅/AI/단기 기억/Context/장기 기억과 신규 RAG·공유 모델 잠금을 함께 실행한다. 성공과 develop 정상 병합의 최종 근거는 PR/Jira에 기록하고 확인 후 완료 처리한다. 실패·미실행 항목은 통과로 기록하지 않는다.

## 제약·다음 작업

작은 학습 자료/단일 인스턴스 기준이며 OCR·표/수식 복원·공개 자료 승인·URL 수집·HNSW/reranker는 포함하지 않는다. 초기 자료30개/학생·128KiB·텍스트32KiB·20페이지·100청크, embedding1024·exact top5, context2560 한도다. 개인정보 필터·source label 검증은 의미적 정확성/완전한 개인정보 탐지를 보장하지 않는다. 실제 모델의 작은 fixture 측정과 운영 recall/p95/SLA를 구분한다. 운영 부하/백업 물리 삭제·정책은12단계다. 다음10단계 GraphRAG는 이번 단계 종료 후 사용자 확인을 받아 진행한다.
