# 12단계 통합 테스트·보안 검증 계약

2026-12-03, Java21, TUT-15/WBS12.01~12.08/TUT-97~104. 11단계 PR12/45aec11 완료 후 사용자가 승인했다. 개인정보 운영 범위는 사용자가 **개발·검증 전용: 가상 데이터만 사용**으로 확정했다. 실제 학생 운영/배포 승인을 의미하지 않는다.

## 회귀·보안

기존 ENV/AUTH/CHAT/JOB/MEM/CTX/LONG/RAG/GRAPH/UI 필수 긍정·거절·경합·장애를 실제 Compose/PG/Redis/Neo4j와 고정 fixture로 재실행하고 Linux CI·Java21·프런트엔드 타입/빌드를 확인한다. 신규 발견 결함은 재현→수정→해당 시험과 필수 회귀를 수행한다. 특히 사용자 전환 중 비동기 CSRF/refresh에 이전 변경 요청이 새 사용자 자격으로 실행되는지 확인한다.

고정 버전/체크섬의 SBOM·취약점 도구와 최신 유효 advisory DB로 npm/Python/Java 및 컨테이너 OS 의존성을 검사한다. 실제 image/lock·resolved artefact를 근거로 SBOM을 생성한다. source/history/가상 민감 marker의 로그를 검사하되 실제 비밀·대화는 출력/커밋하지 않는다. 스캐너 장애/미지원/DB 갱신 실패는 통과가 아니다. critical 및 적용 가능한 high는 수정하거나 구체적 근거·기한을 갖춘 비적용 판정을 검증한다. 일반적인 무시/스캔 비활성화는 하지 않는다.

## 성능·자원

지연 분석에서는 동일50명/25방/250 POST·250 GET·500 WS 수신 조건을 유지하고, Outbox 생성→게시·게시→소비 트랜잭션 시작 시각을 PostgreSQL에서 집계한다. 생성은 커밋 이전, processed_at은 소비 트랜잭션 시작 시각이므로 커밋/실제 전송 완료 시각과 혼동하지 않는다. 필요 시 가상 부하 중 JVM QUIT thread dump의 stack/class만 ignored 산출물에 추출해 대기 경로를 확인한다. 본문·자격정보·환경변수를 수집하지 않는다. 인가/회수·DB 커밋 후 전달·lease/멱등/재시도 조건을 유지한 범위에서만 최적화하고 같은 부하·기존 경합/장애 시험으로 재검증한다.

소유 가상50명으로 실제 REST/WS/일반 메시지의 동시 부하를 가하고 표본 수·동시성·p50/p95·오류/중복/누락을 기록한다. 별도 가상 모델 queue 시험은 queue age/직렬화·대기를 측정한다. 실제 고정 bge-m3/gemma4와 context/model lease·입출력 사용량·완료 지연·호스트/컨테이너 메모리를 제한 표본으로 평가한다. 기존16GB CPU 환경과 모델 파일/다른 프로젝트 볼륨을 유지한다. PRD의 p95 후보 목표 달성 여부와 운영 한계를 구분하며 fixture·단일 CPU 표본을 SLA/학습효과로 주장하지 않는다.

## 백업·삭제 복원

PostgreSQL17의 실제 pg_dump/pg_restore로 **원본 DB를 건드리지 않는 명시적 검증용 scratch DB**에서 복구한다. 스키마는 Flyway로 생성된 DDL을 재생하고 데이터는 소유 가상 fixture만 복제한다. 백업과 최신 삭제/철회 ledger는 별도 AES-GCM 암호화 artefact로 보관하며 키는 환경변수에만 둔다. 원본 key를 재생성하지 않는다. 오래된 backup 이후의 계정/세션/기억/자료 삭제·권한 철회·suppression/version을 최신 ledger로 우선 적용한다. 신뢰된 최신 ledger hash/출처가 없거나 무결성/범위가 틀리면 복구를 격리한 채 거절한다. 오래된 ledger로 RPO0을 보장한다고 주장하지 않는다.

복원한 기존 JWT/version·실행 attempt/generation/head·추출 예약을 무효화하고 기존 상담은 닫아 재로그인/새 상담에서만 재개한다. Redis 인증/queue/checkpoint와 Neo4j를 과거 상태로 서비스에 연결하지 않는다. PostgreSQL 원본/삭제 ledger를 기준으로 파생 상태를 비우거나 재구성한다. 격리 Neo4j/소유 Redis key와 실제 PG guard로 stale 쓰기·파생 부활 거절을 검증한다. 검증 DB/컨테이너/네트워크/파일은 생성 nonce와 정확한 allowlist로만 정리하고 원본 서비스 DB·볼륨은 삭제/초기화하지 않는다. 운영 복원은 별도의 승인·오프호스트/키 관리·최신 ledger 확인 전에는 개방하지 않는다.

## 정책·완료

[개발 개인정보 정책](PRIVACY_POLICY.md)에 대상/처리 근거/일반 채팅·교사 권한·원본/백업 기한을 기록한다. 자동 fixture는 즉시 정리, 검증용 암호화 백업은 최대7일, 수동 개발 가상 원본은 최대30일을 기본으로 한다. 실제 학생·만14세 미만 정보는 이번 환경의 수집 대상이 아니다. 기능상 장기 기억의90~365일 TTL은 가상 데이터로만 검증하며 실제 운영 보관 근거가 아니다.

미실행/실패·후보 목표 미달과 성공을 구분해 최종 보고/운영 runbook에 기록한다. 해당 작업의 필수 검증·보안 차단 해소·PR/develop 정상 병합 후 Jira 작업을 완료하고 모든 선행 작업 이후 TUT-104 마일스톤을 판정한다. 실서비스 출시/개인정보 처리 승인은 이번 완료 범위가 아니다.

근거: [PostgreSQL17 pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html), [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html), [Anchore artefact 검증](https://oss.anchore.com/docs/installation/verification/), [SBOM 지원 범위](https://oss.anchore.com/docs/capabilities/sbom/).
