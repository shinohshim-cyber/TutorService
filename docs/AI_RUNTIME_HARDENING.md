# TUT-99 AI 서비스 권한 제한 및 실제 통합 검증

2026-12-07 사용자 승인. [후보 High 검토](AI_CANDIDATE_HIGH_REVIEW.md)에서 발견한 설정 누락을 현재 개발용 Bookworm AI3개 서비스에 보완한다. 개발·검증/가상 데이터 전용이며 Trixie 채택·패키지/이미지 교체·취약점 면제를 수행하지 않는다.

## 변경과 적용 경계

- Compose의 ai-service/ai-worker/memory-worker에 `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`를 명시한다. 기존 UID10001·read-only·tmpfs·모델 잠금 volume·네트워크/환경·DB 권한은 유지한다.
- 적용 전9개 서비스 healthy·원래 이미지/volume/설정·로컬 tag와 실행 이미지 일치를 확인한다. 활성 AI/추출 작업이0인지 검사하고 frontend/backend 진입을 잠시 중지한 뒤 다시 검사한다. 작업이 생기면 적용을 중단하고 진입 서비스를 복구한다.
- AI3개만 같은 로컬 이미지로 no-build/pull never 재생성한다. AI service→기존 backend 재시작→worker2개→기존 frontend 순서로 기동하고 실제 PID1 상태를 검사한다. 데이터 서비스는 재생성하지 않는다. 기존 AI 컨테이너 ID는 바뀌며 이미지 ID와 named volume은 유지한다.
- 비밀값 없는 manifest/rollback override는 ignored outputs/ai-hardening/<nonce>에 저장한다. 실패 시 기록된 image와 기존 cap/security 설정을 명시한 override로 AI3개를 복구하고 원래 진입 서비스를 다시 시작한다. 원래9개 ID를 그대로 복구했다고 주장하지 않는다. 강제 종료 시 manifest 기반 `--recover`를 사용한다. volume 삭제·prune은 금지한다.

## 검증

`verify-ai-hardening.py`는 대상 프로젝트/이미지·UID10001/read-only/비특권·ALL drop/추가 cap 없음/NNP 설정을 확인한다. 각 서비스의 실제 PID1 및 새 Python/exec 자식에서 NoNewPrivs=1과 Inh/Prm/Eff/Bnd/Amb capability=0, UID/GID를 검사한다. 자체 진단 프로세스의 setuid(0)/raw socket 생성이 거절되고 /tmp의 소유 임시 파일 쓰기가 가능한지도 확인한다. 패킷 전송·공격용 입력·특권 바이너리 악용은 하지 않는다.

설정/상태가 약화된 경우를 거절하는 단위시험과 복구 대상/원래 이미지·volume 불일치 거절을 검증한다. 새 검사를 필수 CI에 포함하고 로컬에서는 환경/schema·AI 비동기/스트리밍·단기 기억·Context·장기 기억·Vector RAG/PDF·공유 모델 잠금·GraphRAG의9개 기존 명령을 순차 실행한다. fixture 재생성/복구 뒤 권한 상태를 다시 검사한다. 실제 모델 품질/AI 부하·운영 승인·백업 복원은 이 검증으로 대체하지 않는다.

## 판정

기능 실패·미실행은 통과로 기록하지 않는다. 성공해도 raw 후보 High62/별도 미수정61, 마지막 전체 High498/Critical26 및 공급자 근거 만료 차단은 남는다. 이 조치는 권한 상승을 제한하는 방어이며 CVE 수정판이 아니다. TUT-99 진행 중·초안 PR16·develop 미병합을 유지한다.

## 실제 적용 결과

`outputs/ai-hardening/6e1713921cdb`에 비밀값 없는 manifest/복구 override·로그를 보존했다. 적용 전9개 healthy·활성 AI/추출 작업0·로컬 AI tag와 실행 image ID 일치를 확인하고 진입 중지 후 작업0을 다시 확인했다. 기존 Bookworm AI3개만 같은 이미지로 재생성했다. backend/frontend는 기존 컨테이너를 재시작했으며 데이터 서비스는 재생성하지 않았다.

실제9개 통합 명령이 모두 exit0이며 최종9서비스 healthy·모든 image/volume·비AI6개 container ID 보존을 확인했다. AI3개 ID는 적용/fixture 재생성으로 바뀌었다. 적용 직후와 모든 시험/복구 뒤 각각 AI3개에서 다음을 검증했다.

| 검증 | 실제 결과 |
| --- | --- |
| user/read-only/privileged | 10001:10001 /true /false |
| Config CapDrop/CapAdd/SecurityOpt | ALL /없음 /no-new-privileges:true |
| PID1·exec·child의 NoNewPrivs | 모두1 |
| PID1·exec·child의 Inh/Prm/Eff/Bnd/Amb | 모두0 |
| real/effective/saved/fs UID 및 GID | 모두10001 |
| 진단 프로세스의 setuid(0)/raw socket | 모두 거절, 패킷 전송 없음 |
| /tmp 자체 임시 파일 쓰기/정리 | PASS |
| 환경/Flyway/schema·AI 비동기/스트리밍·단기/Context/장기 기억 | PASS |
| Vector RAG/PDF child·모델 잠금·GraphRAG/Neo4j 장애/삭제 | PASS |
| 단위시험 | 보안44개 PASS(기존38+권한/복구6) |

[공개 근거](../verification/ai-hardening-20261207.json)에 before/after 리소스·초기/최종 커널 상태·각 명령 시간/로그 hash·입력 Git/실측 hash를 기록했다. 기존 전체 raw 이미지 inventory와9개 image ID가 같으며 새 공개 기록까지10개 입력/참조 무결성 검증을 수행한다. CI도9서비스 기동 직후와 fixture/50명 시험 뒤 실제 권한 검사를 실행한다. 최신 head의 필수 CI 결과는 PR16/Jira에 기록하며 이전 head로 대체하지 않는다.

자동 rollback은 실제 장애를 유발해 실행하지 않았다. 복구 recipe의 Compose 파싱과 경로/hash/리소스 거절 단위시험을 통과한 범위이며 실장애 rollback 통과로 주장하지 않는다. 원본 named volume·비밀값·DB schema·앱/모델/이미지 버전은 유지했다. 실제 LLM 품질/AI50명 부하·운영 데이터/백업 복원·Trixie 채택은 미실행이다. 이전 후보 컨테이너의 권한 관측은 과거 이력으로 보존하며 이번 실제 적용은 기존 Bookworm 개발 서비스 대상이다.

변경 파일: `infra/compose.yml`, `scripts/apply-ai-hardening.py`, `scripts/verify-ai-hardening.py`, `scripts/tests/test_security_ai_hardening.py`, `.github/workflows/environment.yml`, `scripts/verify-security-evidence.py`, 공개 JSON, README/TASKS/TEST_PLAN/LOCAL_SETUP/SECURITY/PHASE_12_REPORT/SECURITY_FOLLOWUP_20261207/AI_CANDIDATE_HIGH_REVIEW와 이 문서.

근거: [Docker 권한 옵션](https://docs.docker.com/reference/cli/docker/container/run/#optional-security-options---security-opt), [Compose override 병합](https://docs.docker.com/reference/compose-file/merge/).
