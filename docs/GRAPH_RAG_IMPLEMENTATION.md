# 10단계 GraphRAG 구현 계약

2026-12-03, Java21, TUT-13/WBS10.01~10.06/TUT-86~91. 9단계 PR10(d103444) 이후 범위이며11단계 통합 UI/분석은 포함하지 않는다.

## 원본과 개념

PostgreSQL/Flyway V11이 초기 foundation-math-v1 개념·alias·PREREQUISITE_OF DAG, 학생 observation, 투영 outbox/버전·실행 참조를 소유한다. 초기 수학 개념 카탈로그는 자체 작성 학습 지원용이며 국가 교육과정 인증을 주장하지 않는다. 자유로운 LLM Cypher/개념/관계 생성은 제공하지 않는다. 허용 ID·관계 유형·self-loop/순환·버전을 양쪽 게시 관문에서 검사한다.

학생 관찰은 유효한 WEAKNESS 장기 기억의 명시적 본인 진술에서 가장 구체적으로 일치한 개념 하나를 연결한다. 별도 PG observation ID·memory/revision·confidence·expiresAt을 보존한다. 단일 오답으로 능력·성격을 확정하지 않고 SELF_REPORTED_DIFFICULTY로 표현한다. 원문을 그래프에 복사하지 않는다. 수정/삭제는 기존 기억 관리 API를 사용하며 새 관찰 CRUD로 재추출 억제 정책을 우회하지 않는다. source/계정/세션 정정·만료 시 PG 현재성 검사로 즉시 차단한다.

## Neo4j와 동기화

Python Neo4j6.x driver/기존5.26 LTS 조합을 해시 lock으로 고정하고 실제 연결을 검증한다. 외부 진입점은 Spring, 내부 FastAPI tutor:graph JWT/bodyHash/30초만 허용한다. Neo4j Community의 기존 내부 자격을 사용하며 제한 RBAC 계정을 구현했다고 주장하지 않는다. 새 공개 포트/서비스/키는 추가하지 않는다.

TutorConcept/TutorDocumentChunk/TutorStudent/TutorObservation/TutorGraphScope/TutorGraphSchema를 사용해 다른 그래프 데이터와 구분한다. schema/unique는 별도 graph_migrations/V001 Cypher·checksum ledger로 명시 적용한다. 서버 시작 시 자동 DDL을 수행하지 않는다. 불일치한 ledger/constraint는 사용하지 않는다.

PG source trigger는 문서·청크·기억/출처·계정 변경과 같은 트랜잭션에서 scope별 desiredVersion/token/dirty를 기록한다. 초기 데이터도 backfill한다. 별도 Spring graphScheduler가 사용자→control→문서→scope 잠금 순서로 snapshot을 claim하고 HTTP 중 잠금을 해제한다. Neo4j는 scope write lock 아래 version/token CAS 후 해당 scope의 노드만 한 트랜잭션으로 교체한다. tombstone scope를 유지해 늦은 옛 투영의 재생성을 막는다. PG ack는 claim lease/desired version 조건부이며 장애는 bounded backoff로 durable 재시도한다. Graph 삭제 실패 중에도 PG deny가 우선한다.

문서 snapshot은 현재 READY revision의 청크 ID/개념/출처 metadata만 보낸다. 학생 snapshot은 현재 유효한 본인 관찰만 보낸다. 학생 간 관계를 만들지 않으며 학생에서 타 학생을 경유하는 탐색을 허용하지 않는다. 원문·이메일·대화·기억 본문·토큰은 Neo4j/로그에 저장하지 않는다.

## 검색과 실행 참조

질문의 허용 alias 최대3개를 seed로 사용하고 명시 개념이 없을 때 본인의 유효한 어려움 관찰을 seed로 쓴다. 고정 Cypher는 Concept의 선수 관계만 최대2hop 탐색하고 후보50개로 제한한다. owner/유효 grant인 현재 문서 목록(초기 최대200개)을 파라미터로 제한하고 개인 관찰은 본인 Student/관찰 ID에만 한정한다. 반환값은 IDs/version/token이며 label·본문·개인 근거는 PG에서 다시 얻는다. 반환 경로 깊이는 PG의 원본 DAG/seed로 계산해 대조하고 chunk의 개념 일치도 현재 PG 본문에서 재검사한다. LLM/클라이언트 studentId/filter/Cypher는 받지 않는다.

Spring은 현재 PG catalog/student/doc scope version/token, memory revision·만료·유효 출처, 문서 READY/profile/revision·ACL을 재검사한다. 오래된 scope나 근거는 버린다. 유효 graph 후보를 vector top5와 중복 제거해 결합하고 초기 graph 후보 최대2개를 top5에 반영한다. graph 학습 경로는 신뢰된 카탈로그 label/깊이·검증된 본인 진술 여부를 인용 데이터로만 제공한다. 별도 job graph context/관찰 참조를 attempt/fence별로 저장하고 checkpoint/최종 응답 관문에서도 현재성을 재검사한다. 기존 자료 label 정책과 입력2560 예산을 유지한다. 그래프/자료/장기 기억을 줄여 현재 질문을 보존한다.

공개 search는 HYBRID(default)/VECTOR 비교 전략만 허용한다. graph 없음/준비 중/장애/지연은 명시한 VECTOR_ONLY 사유와 함께 기존 Vector 결과를 제공한다. PG ACL/권한 검증 실패는 우회하지 않는다. 그래프가 없거나 실패해도 인증·일반 채팅·기존 기억은 독립적으로 동작한다.

## 검증과 완료

schema 재적용/checksum/driver·DAG/허용 ID·투영 중복/순서 역전·개인 범위/근거/만료·고정2hop/50·scope/문서 ACL 재검사·삭제/회수/계정/세션/기억 정정·Neo4j 중단과 복구·지연/poison graph·실제 Vector 대비 추가 효과·UI/실제 모델/기존 회귀를 검증한다. 작은 fixture 지표와 운영 p95/SLA를 구분한다. 필수 CI·develop 병합 확인 후 Jira를 완료 처리한다. 신규 전체 분석 UI는11단계다.

근거: [Neo4j Python driver 호환성](https://neo4j.com/docs/python-manual/current/install/), [고정 쿼리/트랜잭션](https://neo4j.com/docs/python-manual/current/transactions/), [constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/).
