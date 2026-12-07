# TUT-99 격리 AI 후보 통합 검증

2026-12-07. Python 3.12 Trixie 후보는 제품 AI 이미지 전환 전에 별도 Compose 프로젝트에서 검증한다. 개인정보 범위는 개발·검증 전용 가상 데이터다.

## 실행 계약

- 후보 Dockerfile의 runtime target은 제품과 같은 해시 고정 requirements.lock 및 비특권 UID, 모델 잠금 디렉터리를 사용한다. 기본 tests target은 기존 Linux 단위 시험을 유지한다.
- 실행기는 `outputs/ai-candidate/<12자리 nonce>`에 새 자격정보와 복구 manifest를 만들고 `tutorservice-candidate-<nonce>` 프로젝트만 생성한다. 원래 `.env`를 복사하지 않는다.
- 후보의 모든 서비스는 사전 확인한 로컬 이미지 ID로 고정한다. AI 세 서비스만 새 runtime 이미지로 교체한다. build/registry pull을 금지하며 새 프로젝트 전용 named volume과 네트워크를 사용한다. 외부 volume/기존 volume 연결을 거절한다.
- 원래 9개 서비스가 healthy이고 활성 AI/추출 작업이 없는지 확인한다. 자원을 위해 기존 서비스를 잠시 중지한 후 같은 loopback 포트에서 후보를 실행한다. 검증 중에는 기존 UI를 사용할 수 없다.
- 환경/Flyway, Neo4j schema, AI 비동기·스트리밍, 단기 기억·취소/삭제/fencing, context, 장기 기억, Vector RAG, 공유 모델 잠금, GraphRAG를 순서대로 실행한다. 기존 검증기의 기본 실행 대상은 바꾸지 않는다.
- finally에서 후보 프로젝트만 정지하고 원래 컨테이너 ID를 의존 서비스부터 다시 시작한다. 원래 이미지/volume/컨테이너 ID와 healthy 상태를 대조한다. 복구 재실행은 `--recover <manifest>`로 가능하다. 프로세스 강제 종료 시 이 명령을 실행한다.
- 후보 컨테이너와 가상 데이터 volume은 정지 상태로 남긴다. 원래 데이터와 다른 프로젝트 자원은 삭제하지 않는다. 성공 여부·단계별 exit code/시간·로그와 이미지 ID를 기록하며 자격정보/원문 로그는 공개하지 않는다.

## 판정과 한계

실제 PostgreSQL/Redis/Neo4j 및 HTTP/WS/worker 통합에 프로토콜 모델 fixture를 사용한다. 실제 LLM 답변 품질·50명 부하·운영 데이터 이전·백업 복원·보안 통과를 증명하지 않는다. 후보가 기능 시험을 통과해도 OS 교체를 자동 적용하거나 TUT-99를 완료하지 않는다. 기존 High/Critical 차단은 별도로 해결해야 한다.

## 실행

```powershell
docker build --target runtime -f verification/ai-base-candidate/Dockerfile -t tutorservice-verification-ai-trixie:runtime ai-service
python scripts/verify-ai-candidate.py --image tutorservice-verification-ai-trixie:runtime
```

## 변경 파일과 책임

| 파일 | 변경 |
| --- | --- |
| `scripts/verify-ai-candidate.py` | 새 비밀값/프로젝트/volume·이미지 ID 고정, 가상 통합 실행, 기존 컨테이너 복구 manifest |
| `scripts/verification_scope.py` | opt-in scope/path 검증, host 비밀값/Compose 설정 차단, build/pull/삭제 금지 |
| `scripts/verify-environment.py` | 기본 실행 호환 및 격리 대상/환경/출력 경로 제공 |
| `scripts/verify-chat.py`, `verify-ai-async.py`, `verify-long-memory.py` | 선택한 env 파일 사용 |
| `scripts/verify-memory.py` | 현재 선택한 프로젝트로 DNS 복구 fixture 소유권 검증 |
| `scripts/verify-ai-async.py`, `verify-context.py`, `verify-rag.py`, `verify-graph.py` | 격리 출력 디렉터리 사용 |
| `verification/ai-base-candidate/Dockerfile` | production lock의 runtime target, 비특권 모델 잠금 디렉터리, 같은 runtime의 tests target |
| `scripts/tests/test_candidate_isolation.py`, `.github/workflows/environment.yml` | 격리/복구 보호9시험 및 필수 CI 연결 |
| `scripts/verify-security-evidence.py` | 추가 공개 근거의 Git/실측 입력 및 기존 전체 검사 참조 hash 검증 |
| README, TASKS, TEST_PLAN, LOCAL_SETUP, PHASE_12_REPORT, SECURITY_FOLLOWUP_20261207, 이 문서 | 범위·실행·결과·잔여 기록 |

## 실패 기록과 보완

첫 프로젝트 `tutorservice-candidate-b99b4d7bb96c`는 환경/schema 통과 후 AI 시험의 `kill` 장애 주입이 허용 목록에서 빠져 중단됐다. 이어 Neo4j 이미지가 자동 생성한 익명 `/logs` volume 때문에 초기 복구 관문이 멈췄다. 두 문제는 검증 실행기의 결함이며 통합 통과로 세지 않는다.

`kill`/`logs`를 프로젝트 범위 안에서 허용하고 새 후보의 `/logs`는 프로젝트 전용 named volume으로 명시했다. 익명/외부 volume은 통합 시작 전에 거절한다. 복구는 volume을 삭제하지 않는 자체 프로젝트 정지이므로 잘못된 mount 때문에 원래 서비스 복구까지 차단하지 않도록 분리했다. 수동 recovery 명령으로 원래9개 컨테이너/이미지/volume ID와 healthy를 확인한 후 새 nonce 프로젝트에서 전체를 다시 실행했다. 보안 시험의 동적 import 경로 누락도 수정해 기존31시험을 다시 통과했다.

비교 집계의 Windows 기본 cp949 디코딩과 SBOM 메타데이터 필드 조회 실패는 원본을 보존하고 UTF-8/실제 스키마로 보완했다. 원본 검사 결과를 수정하거나 실패를 보안 통과로 해석하지 않는다.

## 같은 범위의 runtime 비교

| 항목 | 기존 Bookworm AI | Trixie 후보 runtime |
| --- | --- | --- |
| 의존성 | production requirements.lock | 같은 production requirements.lock |
| SBOM artefact | 183 | 167 |
| raw High | 91 | 62 |
| raw Critical | 4 | 0 |
| 보안 게이트 | 실패 | 실패 |

Syft1.57.2/Grype0.122.1 및 같은 DB(2026-12-06T06:20:04Z),72시간/hash/업데이트·기본 제외 해제 정책으로 실제 이미지 두 개를 검사했다. CPE/패키지별 일치 수이며 고유/악용 가능 취약점 수가 아니다. 이 비교는 dev 의존성이 포함된 이전 후보171 artefact와 구분한다. 제품9서비스 전체를 새로 검사한 결과로 확대하지 않는다. 원래9이미지 ID는 마지막 전체 검사 r2와 모두 같으며 이전 전체 raw High498/Critical26과 공급자 OVAL 만료 차단은 남아 있다.

## 최종 실행 결과

새 프로젝트 `tutorservice-candidate-6c2bf86dd927`의9개 명령이 총792.844초에 모두 exit0이며 finally 복구도 통과했다. 원래9개 컨테이너/이미지/volume ID가 실행 전과 같고 모두 healthy다. 제품 AI는 Bookworm 그대로이며 두 후보 프로젝트는 정지 상태로 가상 데이터와 함께 보존했다. 기존 volume 삭제·초기화·제품 이미지 전환은 수행하지 않았다.

| 검증 | 결과 |
| --- | --- |
| 환경/Flyway V1~11·DB 역할/접속·Redis/Neo4j | PASS |
| 명시적 Neo4j schema | PASS |
| 비동기/순차 작업·Outbox/PEL/ACK·취소/삭제·스트리밍·worker SIGKILL | PASS |
| 실제 Redis Saver/PG head·재시작/DNS 복원·24h TTL/active pin·late saver/삭제 경합·Redis 장애 | PASS |
| Context budget/summary·정정/삭제 lineage·provider 초과 거절 | PASS |
| 장기 기억 출처/상충/정정/삭제·재추출/fencing·원자 게시/만료 | PASS |
| pgvector/수집/PDF child·ACL/회수·late embed/차원/가짜 인용·SIGKILL lease 복구 | PASS |
| 두 컨테이너 공유 모델 잠금·소유 helper SIGKILL 후 잠금 해제 | PASS |
| Graph 투영/ACL/tombstone·본인 취약점·Neo4j outage VECTOR_ONLY/복구·삭제 전파 | PASS |
| Linux Python | 125 PASS,4.99초. runtime filesystem이 시험 이미지의 parent 계층과 같음 확인 |
| 격리/복구 보호 및 보안 거절 시험 | 9 PASS +31 PASS |

단계별 시간·실행 이미지·로그/SBOM/report hash·Git/실측 입력은 [공개 근거](../verification/ai-base-candidate/integration-20261207.json)에 기록했다. `verify-security-evidence.py`가 기존4개 기록과 새 입력/전체 검사 참조를 합쳐6개 입력/참조 검증을 수행한다. Windows CRLF 실측 hash와 Git LF/blob hash를 분리하며 원본을 덮어쓰지 않는다. raw 로그/새 자격정보는 ignored outputs에만 남긴다. 필수 최신 커밋 Linux CI의 최종 결과는 PR16/Jira에 기록하며 이전 head의 성공으로 대체하지 않는다.

실제 LLM 품질/50명 AI 부하·운영 데이터 이전·삭제/백업 복원·arm64·후보 제품 채택은 미실행이다. 다음은 후보 util-linux 계열 등을 포함한 잔여 High 항목의 정확한 공급자 수정판/파일·조건 판정과 기존 Critical/High 차단 해소다. 기능 호환성이 통과해도 보안 검증을 완료하거나 실제 학생 운영을 승인하지 않는다. TUT-99 진행 중·PR16 초안·develop 미병합을 유지한다.
