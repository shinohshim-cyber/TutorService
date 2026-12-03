# 10단계 GraphRAG 작업 보고

2026-12-03, Java21, TUT-13/WBS10.01~10.06/TUT-86~91. [구현 계약](GRAPH_RAG_IMPLEMENTATION.md)을 코드 전에 작성했다. 9단계는 [PR #10](https://github.com/shinohshim-cyber/TutorService/pull/10), develop d103444로 병합했다.

## 구현 내용

PostgreSQL이 자체 작성12개 수학 개념/alias·선수 DAG와 학생 WEAKNESS 기억에 연결된 관찰의 근거·revision/confidence/TTL을 소유한다. 관찰은 본인 진술이며 능력 진단으로 표현하지 않는다. Neo4j에는 ID/개념/출처 metadata만 투영하고 원문·이메일·대화·토큰을 복사하지 않는다. 스키마는 V001 Cypher와 checksum ledger로 명시 적용한다.

원본 변경과 같은 트랜잭션의 dirty scope·단조 version/token, 별도 scheduler의 source snapshot/lease, Neo4j scope 잠금/CAS와 tombstone, 조건부 PG ack·재시도/audit로 투영을 관리한다. HTTP 중 PG 잠금을 유지하지 않는다. 검색은 최대2hop/50후보, 허용 문서200/본인 관찰50과 고정 Cypher만 사용한다. PG의 현재 ACL/revision/profile·기억 source/TTL·scope version/token뿐 아니라 원본 DAG/seed/청크의 개념도 다시 검증한다.

HYBRID 기본/VECTOR 비교와 학습 경로·본인 진술 조회를 추가했다. Vector top5에 그래프 신규 후보 최대2개를 결합해 본문 hash 중복 제거 후5개로 제한한다. 그래프 미준비/변경/장애 시 명시한 사유와 함께 VECTOR_ONLY로 동작한다. 경로는 AI 입력2560 예산에 포함하며 먼저 줄이고, 실행 observation 참조는 attempt/fence와 checkpoint/최종 저장 관문에서 재검증한다. 일반 채팅은 수집하지 않는다.

## 변경 파일

- Backend graph Policy/Repository/Service/전용 scheduler/Controller, V11 migration와 GraphPolicyTest.
- 기존 RagService/DTO/Controller, AiGateway/AiJobsService의 혼합 검색·실행 context/근거 관문.
- AI graph.py·graph_migrations/V001, main/context/tutor/memory/worker 및 test_graph.py, neo4j6.4.1 prod/dev 해시 lock.
- DocumentPanel의 검색 전략/학습 경로/본인 진술 UI, Compose의 기존 Neo4j 내부 자격 연결.
- migrate-graph.py·verify-graph.py, 환경 검증/필수 CI와 README·설계·실행/테스트 문서.

## 실제 검증 기록

아래는 실제 실행 결과다. 실패·미실행 항목은 통과로 기록하지 않으며 최종 필수 CI/develop 병합 근거는 PR/Jira에 연결한다.

Java21 Gradle build 및 JUnit15개, frontend TypeScript/production build 통과. Python Windows pytest66개 PASS/1개 SKIP(Linux flock 전용), 모델 전달 메시지의 graph 인용/예산 시험 포함. Flyway V11 적용과 Neo4j schema/checksum 재적용은 실제 환경에서 성공했다.

초기 통합 검증에서 학생 관찰 Cypher의 CREATE→MATCH 사이 WITH 누락을 발견해 수정했다. 다음 실행은 출처 세션 삭제 후 비동기 기억 정리가 진행 중일 때 새 fixture 작업이 올바르게409 거절돼 실패했다. 테스트가 원본 기억 정리 완료를 기다리도록 수정했으며 실패 실행을 최종 통과에 포함하지 않는다. 정리 helper에서 교사에게 없는 student scope를 기다리던 문제도 수정하고 복구를 finally로 보장했다.

프로토콜 fixture 재검증에서 schema 재적용·투영 멱등/역순/충돌/tombstone, PG ACL/공유 회수,2hop 경로와 hybrid5개, 학생 관찰/실제 worker·삭제 후 직접 stale saver 거절, 출처 세션 삭제/TTL 만료, 오염 scope/관계 거절, 실제 Neo4j 중단·Vector fallback/복구·문서 삭제 전파를 통과했다. 통제된 선수 자료1건이 Vector top5에는 없고 Hybrid에는 포함됐으며 graph 신규 청크2개를 확인했다. 프로토콜 모형의 의미 품질을 주장하지 않는다. `verify-graph.py --live`도 PASS: 실제 bge-m3에서 같은 선수 자료가 Vector top5 미포함/Hybrid 포함(신규2개)으로 확인됐다. 실제 gemma4 worker의 응답 저장·그래프 context, 기억/출처/TTL·지연 fallback·탈퇴 공유 자료 차단·Neo4j 중단/복구/삭제 전파를 함께 검증했다. 작은 단일 선수 자료 표본이며 실제 학습효과·운영 성능 지표로 일반화하지 않는다. UI1440px/390px의 HYBRID/VECTOR 전환·선수 개념·본인 진술 표시, 자료 업로드/공유 회수·AI 인용/원문·교체/재인덱싱/삭제/reload·교사 제외를 PASS했다. 데스크톱/모바일 캡처를 확인했고 가로 넘침/page error/storage 토큰이 없었다. UI 모델은 private 프로토콜 fixture이며 실제 모델 결과와 구분한다. 가상 계정/문서/세션/체크포인트와 graph 투영을 정리하고 실제 모델 설정을 복구했다.

환경 검증은9개 healthy·내부 DB/AI 포트 비공개·React/Spring/FastAPI readiness·pgvector와 DB 역할·독립 Redis JSON/Query·Neo4j 인증 질의·Spring 재시작 후 Flyway V1~11 각1건을 통과했다.

227소스 파일에서 로컬 비밀11개 원문이 없음을 검사했고 Markdown35개의 UTF-8/상대 링크/코드블록·diff check·브라우저 가상 자격정보 제거를 통과했다. 원격 필수 CI는 기존 인증/일반 채팅/AI 비동기·기억/Context/RAG/모델 잠금과 신규 GraphRAG를 함께 검증한다. 성공한 동일 PR head와 정상 develop 병합의 최종 근거는 PR/Jira에 기록한 뒤 완료 처리한다.

## 제약·다음 작업

자체 작성 초기 수학 카탈로그·정확한 alias 연결과 단일 Compose 환경 기준이다. 국가 교육과정 인증/능력 진단·LLM 관계 생성·임의 Cypher·대규모 그래프/검색 최적화·운영 부하/p95/SLA·물리 백업 복구를 완료했다고 주장하지 않는다. 초기 scope 상한과 graph 후보 삽입은 추후 평가로 조정한다. 작은 fixture 비교는 운영 검색 품질 향상 보장이 아니다. 전체 역할별 UI/학습 분석은11단계이며 이번 단계 완료 보고 후 사용자 확인을 받아 진행한다.
