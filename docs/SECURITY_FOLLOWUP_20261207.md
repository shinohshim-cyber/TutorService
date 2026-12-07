# TUT-99 보안 차단 후속 검증

[AI3개 권한 제한 후속](AI_RUNTIME_HARDENING.md)을 기존 Bookworm 개발 서비스에 실제 적용했다. ALL drop/NNP 명시와 PID1/exec/child cap0·NNP1, root/raw socket 거절·tmpfs 쓰기,9개 AI 통합 명령과 최종9healthy/image·volume·비AI6개 ID 보존을 확인했다. 보안44시험과 [새 공개 근거](../verification/ai-hardening-20261207.json)의10개 입력/참조를 검증한다. 실제 rollback은 수행하지 않았으며 recipe/경계 시험과 구분한다. 이 조치는 CVE 수정·Trixie 채택·잔여 High/Critical 면제가 아니다.

후속 승인한 [단일 후보 High 검토](AI_CANDIDATE_HIGH_REVIEW.md)는 raw62개/16CVE 전부를 처리했다. gzip1개는 실제 수정판/파일 무결성을 확인했고61개는 공급자 미수정으로 차단한다. raw 집계를 지우거나 전체9서비스 판정에 승계하지 않는다. 서명 APT21패키지의 installed/candidate가 같아 새 패치는 적용하지 않았다. GNU Info 정확한 누락·ELF source 소유권 연결 보완과38개 단위시험, [새 공개 근거](../verification/ai-base-candidate/high-review-20261207.json)의8입력/참조 검증을 수행한다. 다음은 실제 후보 AI3개 설정에 명시되지 않은 cap_drop/no-new-privileges의 별도 통합 검증이다. 현재 이미지/Compose/서비스는 바꾸지 않았으며 기존 Critical/High·OVAL 만료·미채택/미병합 상태는 남아 있다.

2026-12-07 사용자 승인. c72835c의 AI MVC·DNS 복구 변경과 기존 보안 패치를 유지하고, fix/TUT-99-security-followup에서 최신 실행 이미지의 잔여 보안 차단을 재확인한다. 개발·검증 전용 가상 데이터 범위이며 Java21·기존9서비스·원본 볼륨·비밀값을 유지한다. 선행 PR13/14/15는 초안·미병합이며 기능 CI 성공으로 보안 실패를 대체하지 않는다.

## 수행 순서

1. 안정 상태의 실제9서비스/고유 실행 이미지와 frontend 설치 dev 의존성을 고정 도구·72시간 이내의 유효 advisory DB로 전체 재검사한다. 이전 raw/공급자 근거를 새 이미지에 승계하거나 원본을 덮어쓰지 않는다.
2. 새 SBOM/이미지 hash와 공급자의 최신 Debian/Ubuntu 자료를 대조한다. 수정 버전·실제 파일 무결성을 연결할 수 있는 항목만 별도 판정하고, open/no-dsa·불확실·만료는 차단으로 유지한다.
3. 호환 가능한 공식 수정판이 있는 항목은 정확한 버전·해시와 설계 변경을 먼저 기록한 뒤 적용·관련 회귀·새 보안 검사를 수행한다. OS major/PG collation·인덱스·원본 볼륨 변경을 이번 작업에 임의로 적용하지 않는다.
4. 새 검사·판정·미해결 항목과 후속 호환성 검증 계획을 PR/Jira에 기록한다. Critical/High 근거가 충족되기 전 선행 PR을 병합하거나 TUT-99를 완료하지 않는다.

## 격리 AI 베이스 후보 평가

공식 Python3.12 slim-trixie index digest sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016을 조회했다. [공식 레시피](https://github.com/docker-library/python/blob/master/3.12/slim-trixie/Dockerfile)와 Debian Tracker는 기존 glibc/SQLite 두 항목의 Trixie 수정 상태를 확인할 근거지만 다른 glibc open 항목도 있어 전환만으로 전체 보안 통과를 주장하지 않는다.

AI 제품 Dockerfile/Compose/원본 볼륨을 변경하지 않고 verification/ai-base-candidate/Dockerfile에서 동일 해시 고정 Python 의존성과 현재 app·unit tests를 빌드한다. 테스트 폴더는 명시적인 BuildKit named context로만 전달해 저장소 루트/비밀파일/실제 데이터를 빌드 context에 넣지 않는다. 자원 제한·네트워크 없음·read-only root·tmpfs만 있는 별도 컨테이너에서 Python125개 Linux 시험과 SQLite 확장을 확인하고 후보 SBOM/취약점을 별도 보고한다. 이 시험은 실제 Redis/PG/모델 통합·기억 복구·제품 채택 승인이 아니다. arm64는 미실행으로 남긴다.

격리 후보에서125개 Linux 시험이5.04초에 모두 통과했다. 테스트용 dev 의존성도 포함된 검증 이미지이므로 제품183 artefact 이미지와 패키지 수/원본 CVE 수를 동일 조건처럼 비교하지 않는다. 같은 네트워크 없음·read-only·자원 제한 시험을 필수 CI에 추가하며 제품 Compose 서비스로 자동 승격하지 않는다.

후보의 OpenSSL 세 패키지 수정 후125개가5.00초에 재통과했고, 동일 DB·동일 패키지 수의 후보 raw는 High98→62/Critical0→0이다. 두 조사 CVE(2026-5450/2025-7458)의 raw 일치 수는0이지만 나머지 High가 남아 security_pass=false다. [후보 공개 근거](../verification/ai-base-candidate/result-20261207.json)에 이미지/SBOM/보고서·입력 hash와 범위를 보존한다. Python3.12.16/SQLite3.46.1 SELECT1, glibc2.41-12+deb13u5/SQLite source3.46.1-7+deb13u2를 확인했다. 실제 AI 제품3이미지는 아직 Bookworm이다.

## 실행 기록과 근거

### 같은 OS의 OpenSSL 수정판 적용

서명 APT 조회와 [Debian DSA-6682-1](https://lists.debian.org/debian-security-announce/2026/msg00604.html), [공식 Trixie 패키지](https://packages.debian.org/stable/openssl)를 대조했다. 현재 Neo4j와 격리 후보의 OpenSSL은3.5.9-1~deb13u1이고 같은 Trixie security 저장소에3.5.10-1~deb13u1이 있다. libssl3t64/openssl/openssl-provider-legacy 세 패키지만 정확히 올리고 설치 예정 목록도 그 세 패키지인지 확인한다. Neo4j5.26/JRE/OS major/DB 볼륨·업무 스키마는 유지한다. Bookworm의 OpenSSL/libc6/SQLite 후보는 현재 설치 버전과 같아 이 패치를 다른 OS에 혼용하지 않는다.

후보는 최초 raw High98/Critical0,125시험 PASS를 보존하고 패치 뒤 같은 조건으로 다시 검사한다. Neo4j 패치 후에는 실제 환경·GraphRAG/Neo4j 장애 복구·UI를 검증하고 안정 상태의 새 전체 raw를 수집한다. 이전 raw r3(High534/Critical26)는 변경 전 이력이다. 공급자 평가는 공식 Ubuntu OVAL의 Last-Modified/생성 시각이72시간을 넘어 실제로 거절됐으므로 이전79개 판정을 새 이미지에 승계하지 않는다.

실행 중인 Neo4j의 OpenSSL3.5.10을 확인했다. 패치 후 환경31.047초/GraphRAG209.297초/UI167.938초 모두exit0(합계408.282초), 브라우저4여정 및 소유 fixture 정리/실제 모델 복구 PASS다. 이미지 복구 직후 별도 native/환경/기억3명령도35.250/30.047/131.859초에exit0였다. 검사기 거절·이미지 가용성·실패 진단28시험 PASS다. 후보 APT 조회 첫 시도는cap-drop ALL에서 _apt 권한 전환이 거절돼 실패했으며, 소유 일회용 컨테이너에 필요한 SETUID/SETGID/CHOWN/FOWNER/DAC_OVERRIDE만 허용한 재시도가 성공했다. 원본 서비스에는 이 capability를 추가하지 않았다.

첫 raw 실행 followup-20261207-r1은 Grype의 만료 DB로 중단됐으며 incomplete로 보존한다. C: 여유 약1GB인 환경에서 새 DB/임시 파일을 확보하도록 Grype cache-dir을 ignored .tools/security/grype-db로 명시하고 검사기 자식 프로세스의 TEMP/TMP/TMPDIR만 프로젝트 내부로 고정한다. 실제 검사 cwd도 저장소 루트로 고정한다. 도구 실패는 실제 exit code·정확한 오류 파일 경로를 남겨 조용한 실패와 취약점 발견을 구분한다. DB72시간/업데이트·hash 검증 및 제외 금지는 유지한다.

r2는 실행 중인 PG/Redis의 이전 이미지 ID가 Docker image inspect에서 조회되지 않아 중단됐다. 컨테이너가 실행 중이라는 사실만으로 이미지 원본 검사가 가능한 것은 아니며, 태그의 다른 이미지로 몰래 대체하지 않는다. 활성 AI 작업0건을 확인한 뒤 앱을 정지하고 기존 PG17/Redis8.12 고정 레시피로 이미 빌드된 이미지를 사용해 해당3컨테이너만 원래 named volume 그대로 재생성한다. 앱 프로세스 연결을 갱신한 뒤 환경/기억·이미지 가용성을 검증하고 새 raw inventory를 채집한다. 실패 raw는 보존하며 진행 중 이미지를 바꾼 결과를 전체 검사로 인정하지 않는다.

관련 계약은 SECURITY_ASSESSMENT.md, SECURITY_REMEDIATION.md, TEST_PLAN.md다. 공급자 원본·다운로드 시각·hash·유효 기한을 보존한다. 기존481개 잔여는 이전 이미지의 중복/CPE를 포함한 일치 수로 현재 결과 또는 고유 취약점 수로 취급하지 않는다. 새 전체 raw/별도 판정 결과를 나란히 보고한다.

공식 [glibc CVE-2026-5450](https://security-tracker.debian.org/tracker/CVE-2026-5450)와 [SQLite CVE-2025-7458](https://security-tracker.debian.org/tracker/CVE-2025-7458)를 재확인했다. Bookworm은 취약 상태이며 새 raw 검사를 통해 해당 실제 파일/버전과 다시 연결한다. 공급자 패치 없음은 자동 면제 사유가 아니다.

## 최종 로컬 검증과 잔여

공개 근거 점검에서 Windows 작업 파일의 CRLF와 Git LF 정규화에 따른 해시 차이를 확인했다. 원본 raw의 input_sha256은 실제 검사/빌드에 사용한 바이트 값으로 보존한다. 공개 JSON은 LF로 직렬화하고 저장소 입력의 Git blob ID/SHA256 및 실제 입력 직렬화(git/crlf)를 별도로 기록한다. verify-security-evidence.py는 해당 Git blob에서 공개·실제 입력 해시를 재검증하고 보고서가 참조하는 공개 JSON의 해시도 확인한다. 다른 내용 차이·잘못된 ID/직렬화·해시 불일치는 거절한다. 원본 SBOM/취약점 보고서나 severity/판정은 수정하지 않는다. 새 형식을 선언한4개 공개 기록만 이 계약으로 검증하고 이전 이력의 바이트 계약은 보존한다. 추가 직렬화/무결성3시험을 포함해 보안 거절 시험은 총31개 PASS다.

변경 전 [원본 r1](../verification/security-scan-20261207-r1.json)은 실제 raw label r3, 패치 후 [원본 r2](../verification/security-scan-20261207-r2.json)는 실제 raw label r4다. 두 번 모두9서비스/고유8실행 이미지+Windows frontend dev59개 전체를 검사했다. 검사 전후 이미지/입력 hash가 일치하고 coverage_complete=true다. Grype DB는2026-12-06T06:20:04Z 생성/72시간 이내·hash/업데이트 확인을 통과했다. 원본 보고서는 모두 ignored outputs/security의 label별 폴더에 보존한다.

| 대상 | 패치 전 High/Critical | 패치 후 High/Critical |
| --- | --- | --- |
| Neo4j | 108/0 | 72/0 |
| backend | 42/8 | 42/8 |
| PostgreSQL | 111/6 | 111/6 |
| AI3이미지 각각 | 91/4 | 91/4 |
| Redis 공유/frontend/source 각각 | 0/0 | 0/0 |
| 합계 | 534/26 | 498/26 |

원본 High/Critical 합계560→524는 CPE/배포판·이미지 중복을 포함한 일치 수이며 고유/실제 악용 가능한 취약점 수가 아니다. Medium/Low/Unknown도 원본에 보존했다. **raw security_pass=false**다. 같은 DB/범위에서 Neo4j OpenSSL 세 패키지의 수정으로36 High 일치 항목을 제거했으며 원본에 ignore/VEX/예외를 추가하지 않았다.

[검증·공급자 차단 요약](../verification/security-review-20261207.json)에 회귀·근거 receipt·잔여 Critical ID/대상과 범위를 보존했다. 현재 이미지의 전체 공급자 판정은 완료되지 않았고 assessed_security_pass=false다. 이전79개 허용/481개 잔여를 새 이미지에 그대로 적용하지 않는다. 후보 역시High62가 남아 미채택이다. 최신 커밋의 필수 Linux CI/초안 PR 결과는 TUT-99에 기록하며 기능 CI와 보안 실패를 구분한다.

후속 승인으로 [격리 AI 실제 통합](AI_CANDIDATE_INTEGRATION.md)을 실행했다. production lock runtime의 새 PG/Redis/Neo4j 프로젝트에서9개 통합 명령·Linux125·격리 보호9·보안 거절31시험과 원래9개 컨테이너/이미지/volume ID·healthy 복구가 통과했다. 첫 실행의 검증기 결함/복구 중단은 실패로 보존하고 새 nonce 전체 재실행과 구분했다. 같은 DB의 production runtime 비교는 기존High91/Critical4→후보High62/Critical0으로, 여전히 보안 실패다. [추가 공개 근거](../verification/ai-base-candidate/integration-20261207.json)의 입력/참조를 포함해6개 무결성 검증을 수행한다. 이전 dev 포함 후보 및 전체9서비스 raw와 범위를 구분한다.

다음은 남은 Critical/High의 정확한 배포판·실제 파일/조건별 판정이다. 제품 AI의 OS 전환·PG collation/인덱스·원본 데이터 복원·실제 LLM 부하는 수행하지 않았다. 모든 필수 근거가 충족되기 전 선행 PR13/14/15와 이번 후속 PR을 병합하거나 TUT-99/12단계를 완료하지 않는다.
