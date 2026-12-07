# 12단계 진행 기록

## 2026-12-07 TUT-99 AI3개 실제 권한 제한

[적용/검증 기록](AI_RUNTIME_HARDENING.md)과 [공개 근거](../verification/ai-hardening-20261207.json)에 따라 기존 Bookworm AI3개에 cap_drop ALL/no-new-privileges를 실제 적용했다. PID1/exec/child의 NNP1·모든 cap집합0·UID/GID10001, root/raw socket 거절과 /tmp 쓰기를 적용 직후·fixture 재생성 뒤 각각 확인했다.9개 통합 명령과 최종9healthy·모든 image/volume·비AI6개 ID 보존 PASS다. AI3개 ID는 재생성돼 변경됐으며 모든 원래 ID를 유지했다고 주장하지 않는다. 보안44개 단위시험 PASS, 새 공개10입력/참조 검증과 최신 head CI는 PR16/Jira에 기록한다.

작업0/진입 중지/재확인과 고정 image no-build/pull never, 비밀값 없는 manifest/rollback recipe·복구 경계 거절을 적용했다. 실제 실패 rollback은 실행하지 않았으며 recipe 파싱/거절 단위시험 수준을 구분한다. 데이터 서비스/원본 volume·패키지·DB schema·앱/모델 버전·실제 학생 정보는 변경하지 않았다. raw 후보High62/공급자 미수정61·마지막 전체High498/Critical26·만료 OVAL 차단은 그대로다. 실제 AI 부하/삭제·백업 복원/Trixie 채택은 미완료이며 TUT-99 진행 중·PR16 초안·develop 미병합을 유지한다.

## 2026-12-07 TUT-99 후보 High 실제 근거 검토

[검토 기록](AI_CANDIDATE_HIGH_REVIEW.md)과 [공개 근거](../verification/ai-base-candidate/high-review-20261207.json)에 따라 단일 Trixie runtime의 raw High62/고유16CVE를 전부 처리했다. 별도 판정은 gzip1개 수정/무결성 검증,61개 공급자 미수정이며 raw/assessed 게이트는 실패다. GNU Info 문서 정확한 누락1개와 ELF source artefact의 실제 파일 소유권/MD5/SHA256·계열 검증을 보완했다. 최초 미확인3개는 이력으로 보존했고 최종 미확인0은 안전 판정이나 남은 차단 해소를 뜻하지 않는다.

서명 APT의21개 관련 package 설치/후보 버전이 같아 추가 패치는 하지 않았다. UID10001/read-only·native SQLite FTS5/session/libc/C++ 로드와 고정 Python parser 호출을 관측했다. 실제 후보 AI3개 서비스에 cap_drop/security_opt 명시가 없어 별도 권한 제한 검증이 다음 작업이다. Probe의 권한 제거 조건을 실제 서비스 설정과 혼동하지 않는다. 보안 단위38시험 PASS, 공개8입력/참조 검증 및 최신 head CI는 PR16/Jira에 기록한다. 이미지/앱/Compose/서비스/원본 volume은 변경하지 않았으며 전체 High498/Critical26·만료 OVAL·실제 AI 부하/백업 복원·제품 후보 채택은 미완료다.

## 2026-12-07 TUT-99 격리 AI runtime 실제 통합

[격리 검증 기록](AI_CANDIDATE_INTEGRATION.md)과 [공개 근거](../verification/ai-base-candidate/integration-20261207.json)대로 제품과 같은 production lock의 Trixie runtime을 새 프로젝트/자격정보/PG·Redis·Neo4j volume에서 검증했다. 환경/schema·비동기/스트리밍·단기/Context/장기 기억·Vector RAG·공유 모델 잠금·GraphRAG의9명령 모두exit0이며 원래9서비스의 컨테이너/이미지/volume ID·healthy 복구도 통과했다. Linux125 PASS(4.99초), 격리/복구9·기존 보안 거절31시험 PASS다. 첫 실행의 장애 주입 허용 목록 누락·Neo4j 익명 로그 volume에 의한 복구 중단은 실패로 보존하고 수정/복구 후 새 nonce 전체 재실행과 구분했다.

같은 Syft/Grype/DB로 기존 AI runtime183 artefact의High91/Critical4, 후보 runtime167 artefact의High62/Critical0을 확인했다. 두 단일 이미지의 production 의존성 비교이며 이전 dev 포함171 artefact 또는 새9서비스 전체 검사와 혼동하지 않는다. 원래9이미지는 마지막 전체 raw r2와 같고 전체 High498/Critical26·공급자 근거 만료 차단은 남아 있다. 자동 예외·제품 OS 전환·volume 삭제는 없으며 후보는 정지 상태로 보존했다. 실제 모델 품질/AI 부하·운영 이전·삭제/백업 복원·arm64는 미실행이다. 최신 필수 CI는 PR16/Jira에서 확인한다. 개발·검증 가상 데이터 전용, TUT-99 진행 중·초안·develop 미병합을 유지한다.

## 2026-12-07 TUT-99 재검사 복구·Neo4j OpenSSL 수정

[후속 상세 기록](SECURITY_FOLLOWUP_20261207.md)대로 만료 Grype DB와 조회 불가능한 PG/Redis 이미지 기록을 복구했다. 기존 볼륨을 유지하고 native/환경/기억3명령을 통과했다. 검사기는 D: 프로젝트 캐시·scratch/cwd 고정, 로컬 이미지 ID 가용성/일치 거절과 실제 exit code/오류 경로 기록을 추가했다. 공개 근거의 작업 파일/Git blob 해시 및 LF/CRLF 직렬화 검증까지 총31개 단위시험이 통과했다.

공식 Trixie security의3.5.10-1~deb13u1로 Neo4j의 libssl3t64/openssl/openssl-provider-legacy 세 패키지만 올렸다. Neo4j5.26/JRE/OS major/데이터를 유지했다. 실제 환경/GraphRAG 장애 복구/UI3명령408.282초·브라우저4여정과 fixture/모델 복구가 통과했다. 새 전체 raw는9서비스/고유8이미지+frontend source, coverage_complete=true·security_pass=false다. [패치 전](../verification/security-scan-20261207-r1.json) High534/Critical26에서 [패치 후](../verification/security-scan-20261207-r2.json) High498/Critical26으로36 High 일치 항목이 줄었다. 중복/CPE를 포함한 수이며 고유 취약점 수가 아니다.

현재 공급자 평가 시도는 공식 Ubuntu OVAL의72시간 만료로 거절됐다. 새 이미지의 평가 완료나 이전79개 판정 재사용을 주장하지 않는다. [격리 AI 후보](../verification/ai-base-candidate/result-20261207.json)는 동일 lock/125시험이 패치 전후 모두 통과했고 같은 후보 범위의 raw High98→62/Critical0→0이지만 dev 포함 이미지·미채택 상태다. 제품 AI는 Bookworm을 유지한다. 필수 최신 head CI는 후속 PR/Jira에서 확인하며, 잔여 보안·실제 AI 자원/부하·삭제/백업 복원·최종 검수와 선행 PR 병합은 미완료다.

## 2026-12-04 TUT-99 실행 이미지의 미사용 의존성 제거

공식 Debian 공급자 자료를 재조회했으나 Bookworm의 [glibc CVE-2026-5450](https://security-tracker.debian.org/tracker/CVE-2026-5450)와 [SQLite CVE-2025-7458](https://security-tracker.debian.org/tracker/CVE-2025-7458)는 취약/no-dsa 상태였다. no-dsa를 예외로 인정하지 않고 OS major/glibc 수동 교체·데이터 재초기화 없이 제거 가능한 실행 의존성을 조사했다. PostgreSQL libsqlite3-0의 설치 역의존성은 gpg이며, PG17 서버/확장81개 native 파일에서 SQLite 링크가 없음을 확인했다. backend JRE native37개도 curl/SQLite 링크가 없고 앱·healthcheck는 curl을 호출하지 않는다. Python `_sqlite3`는 실제 확장 파일이 있으므로 AI 이미지에서는 SQLite를 제거하지 않았다.

backend 실행 단계에서 curl/libcurl4 정확히2개, PostgreSQL 최종 단계에서 gnupg/gpg/gpg-wks-client/gpg-wks-server/libsqlite3-0 정확히5개만 제거한다. Dockerfile은 모의 purge 목록을 비교한 뒤 실제 제거하며 autoremove하지 않는다. JDK 빌드 도구와 OpenSSL/CA·PG17/pgvector0.8.7·AI Python은 유지했다. 새 backend/PG 이미지는 원본 볼륨으로 교체하고 AI3서비스를 재시작해 DB 연결을 갱신했다. 원본 볼륨·비밀값·모델 파일은 변경/삭제하지 않았다.

새 scripts/verify-runtime-minimal.py와 필수 Linux CI 단계는 고정 베이스 대비 Java112파일·PG17의1121파일 전체 hash가 동일함을 검사했다. PG native81파일의 누락 의존성은0이며 JRE37파일의 X11/오디오6라이브러리 누락은 베이스부터 존재하고 전후 동일하다. GUI/오디오 지원을 이번에 검증했다고 주장하지 않는다. 제거 대상 패키지/실제 curl·libcurl·SQLite 파일 부재와 Java/PG 버전 실행, AI SQLite 메모리 SELECT1을 확인했다. hash 명령 오류가 뒤의 sort에 가려지지 않도록 보완한 최종 검증기도 통과했다. [런타임 근거/입력 hash](../verification/runtime-minimal-20261204.json)를 보존한다. 이는 ELF/file 동등성 근거이며 모든 지연 로드/정적 코드의 악용 가능성을 증명하는 자료가 아니다.

실제 순차 native/환경/인증/일반 채팅/AI 비동기/Vector RAG6명령은 모두exit0(434.828초)다. 가상 모델 프로토콜 fixture를 사용하며 새 실제 모델 품질/부하 시험이 아니다. 실제 PostgreSQL·Redis·Outbox/Streams·pgvector·PDF child·학생 권한·취소/삭제/늦은 결과·SIGKILL/재기동 경합을 검증하고 소유 가상 자료/사용자와 원래 모델 설정을 복구했다. 판정기 단위시험26개 PASS, 소스/이력·문서 검증도 수행한다. 새 커밋의 필수 전체 Linux CI와 원본 보안 게이트는 별도 확인한다.

회귀 종료 후 안정 상태의 [원본 r5](../verification/security-scan-20261204-r5.json)를 새로 수집했다. 실제9서비스/고유8이미지+설치된 Windows frontend dev59개 전체, 전후 이미지/입력 hash·DB/필터 계약 검증으로 coverage_complete=true다. security_pass=false, 원본 High569→534/Critical38→26(합계607→560)이다. backend는42/8(기존73/19), PG111/6(기존115/7)이며 각각 artefact269/163이다. 다른 대상의 H/C는 r4와 같고 Medium/Low/Unknown·내부 matcher 억제 원본도 보존한다. 두 이미지에서 실제 파일 제거로 줄어든 H/C tuple47개이며 고유/악용 가능한 CVE 수가 아니다. 원본은 ignored outputs/security/minimal-final-20261204다.

새 [공급자 판정 r2](../verification/vendor-assessment-20261204-r2.json)는560tuple 전부 수집 완료다. Debian 수정/무결성31, Ubuntu OVAL false/무결성45, 최신 USN 수정/무결성3, 공급자 affected/open461, unresolved20이다. 근거 확인79개와 잔여 차단481개를 구분하며 직전 차단496개에서15개가 줄었다. raw 감소47개 중32개는 기존에도 공급자 비적용 조건이 확인된 curl 항목이었으므로 차단 감소와 같은 수라고 주장하지 않는다. raw/assessed_security_pass 모두false, 개별 검사/assessment는 잔여 항목으로exit1이다. 이미지/입력 hash 전후 일치, 공식 자료/기한·실제 파일/패키지·Ubuntu inventory 및 취약 메타데이터 positive control을 재검증했다. 전체 근거는 ignored outputs/security/minimal-assessment-20261204다. 기존 r4/판정과 수동 근거는 이전 이미지의 이력으로 보존하며 새 이미지에 그대로 적용하지 않는다.

남은 glibc·AI Python SQLite·기타 공급자 open/no-dsa와 미확인 파일/CPE·Tomcat 조건은 차단으로 유지한다. 다음은 지원되는 실행 베이스/공급자 수정판의 호환성 평가와 항목별 호출 조건 검증이다. PG OS major를 바꾸는 경우에는 collation/인덱스·백업 복원 영향을 별도로 검증해야 하므로 이번 수정에 섞지 않았다. TUT-99/12단계 진행 중·PR13 초안/develop 미병합이다. 최신 변경의 필수 CI 결과는 PR13/Jira에 정확한 head와 함께 기록한다.

## 2026-12-04 TUT-99 추가 패치·공급자 판정

Java21/기존9서비스·원본 볼륨/비밀값을 유지했다. backend 빌드/실행 OpenSSL/libssl3를 Ubuntu3.0.2-0ubuntu1.31로 올리고 Neo4j5.26 동일 베이스에서 libc6-dev/linux-libc-dev 두 개발 패키지만 제거했다. [판정 계약](SECURITY_ASSESSMENT.md)을 작성한 뒤 scripts/assess-security.py·거절 시험·별도 OpenSCAP Dockerfile·검토된 USN 정책을 추가했다. CI의 보안 단위시험 glob과 README/LOCAL_SETUP/SECURITY/TASKS/TEST_PLAN/패치 문서도 갱신한다. 기존 수동 근거는 당시 이미지의 이력이며 새 이미지의 자동 예외가 아니다.

최종 전체 원본 검사는 [r4 공개 기록](../verification/security-scan-20261204-r4.json), 원본 SBOM/Grype JSON은 ignored outputs/security/vendor-final-20261204에 보존한다. 11:48~11:57 KST 9서비스/고유8이미지+Windows frontend dev59개를 검사했고 coverage_complete=true, security_pass=false다. Neo4j High246→108/Critical20→0, artefact351→349이며 전체 High/Critical tuple765→607이다. 그 외 대상의 H/C는 이전 표와 같다. 이는 개발 파일 제거 전후의 원본 일치 수이며 ignore/VEX나 고유 CVE 감소로 해석하지 않는다.

공급자 통합 판정은11:58~12:01 KST 완료했다. 현재 이미지/입력 hash가 전후 일치하고607개 원본 High/Critical tuple 전부에 별도 판정을 기록했다. [공개 판정/근거 hash](../verification/vendor-assessment-20261204.json), 전체 파일/패키지 근거는 ignored outputs/security/vendor-final-assessment-20261204/assessment.json이다. 수집 완료는 보안 통과가 아니며 raw/assessed_security_pass 모두false, 잔여 차단으로 exit1이다.

| 별도 판정 | 원본 일치 tuple 수 |
| --- | --- |
| Debian 공급자 수정 버전/실제 무결성 확인 | 31 |
| Ubuntu 정확한 OVAL 조건 false/무결성 확인 | 77 |
| 최신 USN 세 CVE 수정/무결성 확인 | 3 |
| 공급자 affected/open 또는 수정 버전 미달 | 466 |
| 자료/지원 조건/파일 근거 미확인 | 30 |

111개는 해당 원본 tuple에 대한 제한된 공급자 근거이며 전체 CVE 해소 수가 아니다. 496개는 계속 차단한다. 예로 Kerberos CVE-2024-37371의4이미지 Critical binary 항목은 실제 source1.20.1-2+deb12u5·수정 기준u2와 라이브러리 파일 hash/MD5를 대조했다. Ubuntu OVAL은 inventory true, 실제 CVE-2022-2068 false와 별도 취약 메타데이터 positive control true를 확인했다. 최신 USN의 OpenSSL 세 항목은 이전 OVAL true도 보존하고 정확한 공지/수정판으로 대조했다. Ubuntu feed는2026-12-05 21:59 KST 이전, 나머지도각72시간/정책 기한 또는 이미지 변경 시 재검토한다.

추가 패치 후 순차 환경/인증/일반 채팅/GraphRAG/UI 5명령 모두 exit0, 합계563.859초다. UI4여정·가상 fixture 정리/원래 모델 복구를 통과했다. 보안 범위/판정 거절 단위시험26개도 PASS다. 새 커밋의 필수 Linux CI는 별도 확인하며 이전 dae1d41의 성공으로 대체하지 않는다.

실패·복구 이력도 보존한다. 초기 OpenSCAP1.3.7의 dpkg 초기화/exit139와1.4.2 전체374MB XML prototype의 Docker EOF/exit125는 유효 판정으로 인정하지 않았다. 당시9컨테이너가 동일 시각 exit255/OOMKilled=false로 종료된 것을 관찰했으나 원인은 확정하지 않았다. 같은 이미지/원본 볼륨으로 복구한 뒤 환경 검증 및 인증/채팅/AI/단기 기억4명령(330.641초)을 통과했다. 원본 XML byte slice·전체 참조 closure로 필요한 정의만 보존하고1.2GB/CPU1 제한과 네트워크 없는 격리 평가로 변경했다. 원본에 없는 취약 버전 메타데이터는 별도 positive control에서만 사용한다.

첫 패치 후 raw 검사는 UI finally의 worker 복구와 겹쳐 종료 inventory 검증이 실패했다(coverage_complete=false). 이를 최종 근거로 쓰지 않고 모든 회귀 종료 후 안정 상태에서 위 r4 전체 검사를 다시 수행했다. 원본 파일과 실패 로그를 삭제/수정하지 않았다. TUT-99 진행 중·PR13 초안·develop 미병합을 유지한다.

기준일2026-12-04, TUT-15/TUT-97~104. 11단계 PR12/develop45aec11 이후 사용자 승인으로 착수했다. 이 문서는 **진행 기록**이며 최종 검수/출시 승인이나 전체 단계 완료 보고가 아니다.

## 확정 범위

사용자가 운영 범위를 **개발·검증 전용: 가상 데이터만 사용**으로 확정했다. [개인정보 정책](PRIVACY_POLICY.md) dev-only-v1에 자동 fixture 즉시 정리, 수동 가상 원본 최대30일, 검증용 암호화 백업 최대7일, 교사의 AI 기록 접근 제한과 일반 대화의 AI 수집 제외를 명시했다. Java21·기존9서비스·Flyway V1~11을 유지한다. [검증 계약](FINAL_VERIFICATION_PLAN.md)을 구현 전에 작성했다.

## 발견 결함과 보완

실제 Chrome/서버/가상 두 계정으로 이전 계정의 이름 변경을 CSRF 대기 상태에 두고 다른 탭의 로그인을 완료했다. 기존 코드에서는 새 계정의 서버 저장 이름이 이전 초안으로 바뀌는 것을 확인했다(기대 '가상 회원', 실제 '이전계정초안'). 같은 출처의 UI가 전송 자격을 늦게 읽는 문제이며 서버 ACL 우회로 분류하지 않는다.

frontend/src/api.ts에 인증 주체 세대를 추가했다. 요청 시작의 credential을 고정하고 CSRF 대기 후·refresh 재시도 전후·응답 반영 전에 주체가 바뀌면 중단한다. 같은 계정의 토큰 rotation은 허용한다. 오래된 refresh 응답/로그아웃도 새 사용자 상태를 덮어쓰지 않는다. 수정 후 동일 CSRF 재현과 서버 조회 시험1건을8.0초에 통과했고 frontend 앱/시험 TypeScript와 production build도 통과했다. 시험의 초기 route 해제/브라우저 종료 대기 실패는 애플리케이션 통과로 계산하지 않았다. refresh 경합 및 기존 UI 전체 여정은 별도로 재검증한다.

최종 `verify-ui.py`는 실제 API/PG의 ACL·전체 집계/KST 날짜와 Chrome E2E4건을 통과했다(1.1분, 가상 모델 fixture). CSRF/401-refresh 중 계정 전환 두 시험에서 이전 PATCH 전송/재시도가 없고 새 계정의 서버 이름·화면 주체가 유지됐다. 기존 역할/키보드/1440·768·390/axe·읽음/오프라인·AI ACK 유실/취소/실패/인용·기억 정정·삭제/개인 분석 격리도 통과했다. 기존 지연 응답 시험은 거절된 응답 본문을 다시 기다리지 않고 원래 응답 내용 확인→전달 완료→새 계정 화면/관계 불변을 검사하도록 보완했다. 첫 전체 실행3 PASS/1 timeout 뒤 최종4 PASS를 구분한다. 소유 fixture/체크포인트를 정리하고 실제 모델 서비스를 복구했다.

## 의존성 검사

Syft1.57.2/Grype0.122.1 공식 배포를 verification/tools.lock.json의 archive SHA256으로 검증해 워크스페이스 전용 도구로 설치했다. 실제 실행9서비스의 고유8이미지와 프런트엔드 source를 대상으로 Syft JSON/CycloneDX SBOM 및 Grype JSON을 생성했다. 초기 source 검사는 dev 의존성 포함이 불충분해 include-dev-dependencies=true로 다시 검사한다. 공개 패키지 보고서 원본은 outputs/security/에 두며 자격정보/가상 사용자 원본을 커밋하지 않는다.

초기 검사에서 OS 패키지·Tomcat11.0.27·빌드 도구 등의 High/Critical이 보고되어 검사는 **실패**했다. dev 의존성을 포함한 frontend 재검사도91 artefact(npm79/go11/binary1)에서 High18/Critical2/Medium7 일치 항목으로 실패했다. 이는 Go 빌드 바이너리의 전이 의존성도 포함하며 배포 JS 번들의 취약점 수를 의미하지 않는다. 동일 패키지가 여러 이미지·업스트림 CPE/배포판 항목에 중복되므로 단순 합계를 고유 취약점 수로 주장하지 않는다. vendor backport/노출 경로·패치 버전 확인과 재검사가 남아 있다. '수정 없음' 상태를 자동 예외 처리하거나 개발 전용이라는 이유로 무시하지 않는다. [Tomcat 공식 보안 공지](https://tomcat.apache.org/security-11.html)를 함께 확인했다. 최신 tag digest 조회는 수행했지만 기존 이미지 잠금 값을 임의 변경하지 않았다.

## TUT-99 보안 패치·최종 로컬 재검사(2026-12-04)

Tomcat embed3종11.0.29·Java21/Node24/Neo4j5.26 이미지 digest, Nginx 공식 새 레지스트리1.30.8, TypeScript6.0.3 JS compiler를 고정했다. AI/PG의 Bookworm PAM/zlib·Nginx/Redis의 Alpine minor별 BusyBox/OpenSSL/zlib를 정확한 버전으로 패치했다. PostgreSQL17/pgvector0.8.7은 유지하며 gosu1.20 공식 소스를 SHA256 고정 Go1.27.4로 재빌드했다. Redis8.12·JSON/Search와 기존 볼륨/비밀값·Flyway V1~11은 유지했다. [패치 입력·항목별 근거](SECURITY_REMEDIATION.md)를 따른다.

변경 파일은 backend의 build.gradle/lock/SHA 검증·Dockerfile, frontend의 package/lock·.node-version·Dockerfile, ai-service/Dockerfile, infra의 compose/images.lock·postgres/redis Dockerfile이다. scripts/scan-dependencies.py와 verification의 고정 설정은 inventory/보고서 충돌·외부 필터·DB 검증·검사 중 입력/이미지 변경을 거절하며, scripts/tests/test_security_inventory.py·verify-redis-image-compat.py를 필수 Linux 기능 CI에 추가했다. 원본 SBOM/Grype JSON은 ignored outputs/security/final-20261204-r3에 보존하고 공개 가능한 이미지/보고서 hash·집계는 [검사 기록 JSON](../verification/security-scan-20261204.json)에 남겼다.

전체 실행9서비스/고유8이미지와 설치된 Windows frontend dev 의존성59개를09:57~10:07 KST에 검사했다. Syft1.57.2/Grype0.122.1, 유효 DB built2026-12-03T06:27:31Z·hash/72시간/업데이트 검증, 빈 사용자 제외/VEX 및 기본 kernel-header 제외 해제를 적용했다. 검사 전후 이미지와 입력 hash가 일치해 coverage_complete=true다. **security_pass=false, 원본 보안 게이트 실패**다. 기능 CI와 구분한다.

| 대상 | 식별 artefact | 원본 High | 원본 Critical |
| --- | --- | --- | --- |
| frontend 실행 이미지 | 70 | 0 | 0 |
| Redis 공유 이미지(2서비스) | 24 | 0 | 0 |
| frontend 설치 dev 포함 source | 59 | 0 | 0 |
| backend | 272 | 73 | 19 |
| PostgreSQL | 168 | 115 | 7 |
| Neo4j | 351 | 246 | 20 |
| ai-service/ai-worker/memory-worker 각각 | 183 | 91 | 4 |

원본 일치 수는 이미지 간 중복·CPE/배포판 중복을 포함하며 고유/실제 악용 가능한 취약점 수가 아니다. Neo4j의137 High/20 Critical은 kernel-header 기본 제외를 해제해 추가로 드러난 범위다. 중간 동일 PG OS 이미지의 Go1.24.6→1.27.4에서 High32/Critical3(35항목)이 제거됐다. Medium/Low/Unknown 결과도 보존하며 위0개를 모든 취약점 부재로 해석하지 않는다. 로컬 frontend source는 Windows 설치 범위이며 다른 플랫폼 optional 의존성이나 빌드 단계 OS 이미지까지 검사했다고 주장하지 않는다.

로컬 검증 결과:

- Java21 strict Gradle build 성공, 현재 JUnit XML17건/실패0/skip0(당일 재빌드는 up-to-date 포함). frontend 앱/설정/시험 TypeScript6.0.3·production build 성공.
- Windows Python66 PASS/1 SKIP(Linux flock는 실제 Compose/CI에서 검증), pytest cache 쓰기 권한 warning1. 건너뜀/경고를 실패 없는 전체67실행으로 기록하지 않는다.
- 패치 적용 중 환경·graph schema·인증·일반 채팅·AI 비동기·단기/Context/장기 기억·Vector/GraphRAG·모델 잠금·UI 순차12명령 성공(합계1304.7초). 실제 API/Chrome UI4여정은 최종 Nginx OS 패치 이미지에서 통과했다. 프로토콜 fixture 검증이며 새 실제 모델 품질/부하 시험이 아니다.
- 위 회귀 뒤 최종 PG gosu/Redis OS 이미지를 적용하고 환경/마이그레이션 재기동·실제 단기 기억/late saver·삭제/취소·TTL·장애·계정 격리를 재검증해 통과했다. 인프라 교체 직후 첫 환경 검증은 readiness503으로 실패했으며 애플리케이션 재시작 후 재시험을 통과했다. 무중단 자동 회복 검증으로 주장하지 않는다.
- 검사 범위/필터/DB fail-closed 단위시험8건 성공. 최종 Redis의 nonce 전용 AOF 왕복·JSON/Search/Streams PEL reclaim/ACK·쓰기·정리를 확인했다. AOF를 끈 별도 컨테이너에서 독립 RDB 파일도 기존→최종 패치→기존 방향으로 복원해 JSON/Search·pending0·추가 쓰기를 검증했고, 소유 자원 정리까지 통과했다. 재빌드 gosu1.20/Go1.27.4의 UID/GID 전환·종료 코드 전달 성공. arm64 실행은 미실행이다.

Tomcat 클러스터 코드 부재와 Ubuntu OpenSSL 단일 backport의 제한된 [수동 근거](../verification/vendor-evidence-20261204.json)를 확보했지만 자동 예외/VEX를 적용하지 않는다. Bookworm glibc/SQLite의 no-dsa와 나머지 CPE·헤더/OS 항목은 실제 호출 조건·파일/공급자 근거별 판정이 남아 있다. 미패치 항목을 통째로 무시하거나 OS major/원본 볼륨을 변경하지 않았다. TUT-99는 진행 중이고 PR13은 초안/develop 미병합이다. 최신 변경 커밋의 필수 Linux CI 결과는 PR13/Jira에서 별도로 확인하며 이전 bcf081a의 성공을 이번 변경 검증으로 사용하지 않는다.

## 후속 검증

채팅 지연 보완은 [상세 기록](CHAT_PERFORMANCE.md)을 따른다. Outbox 최대50건 claim/정산·소비 묶음과50ms poll, 매 전송 fresh 사용자 상태 조회, 중복 인증 조회 제거, Hikari 상한10을 적용했다. 같은 날 기준→최종 수신 p95=30188→2031ms(93.3% 감소), 읽기718→437ms, 쓰기1250→1422ms였다. 쓰기/수신 후보500ms는 미달이다. 최종 Java21 JUnit17·인증/일반 채팅 장애 회귀·UI4여정·50명250메시지/500수신 무결성·소유 데이터 정리를 통과했다. 인가·취소/삭제·DB 커밋 후 전달·lease/멱등 조건은 유지하며 Linux CI/PR/develop 확인 전 완료로 처리하지 않는다.

`verify-source-security.py`는 로컬11비밀값·private key/GitHub token pattern을 현재248소스와 도달 가능한536 Git blob에서 검사했고 Markdown40개의 UTF-8/코드블록/상대 링크도 통과했다. 임의의 모든 비밀 유형이나 실제 학생 데이터 부재를 자동 증명한 것으로 일반화하지 않는다. CI에서도 fetch-depth0 뒤 같은 검사를 실행한다.

50명 부하 시험의 첫 실행은 수신 중 WS 종료와 정리 실패로 실패했다. 시험 클라이언트의2초 heartbeat·소유 manifest·Outbox 행 잠금을 추가했다. 첫 실행 소유 prefix/생성 시각/UUID와50계정·25방을 확인해 정리했으며 원본 DB/다른 사용자는 유지했다. Windows 명령 길이 제한을 피하도록 정리 쿼리는 먼저 검증한 방 ID 목록을 사용했다.

재시험은50명/25방/50실제 WebSocket에서250회 POST·250회 GET·500개 수신을38.641초에 측정했고 누락0/영구 중복0/관찰한 전달 중복0이었다. REST 쓰기 p50/p95=406/969ms, 읽기469/938ms, 송신 시작→WS 수신19110/32406ms였다. **메시지 무결성 검증과 지연 목표 달성은 구분한다.** REST p95는 PRD 후보500ms를 넘었다. 송신→수신은 요청/Outbox 대기·클라이언트 스케줄링을 포함하며 DB 커밋→수신만 분리한 수치가 아니다. 현재 결과를500ms 목표 충족·운영 SLA로 보고하지 않는다. AI 부하/queue age/모델 자원은 이 시험에 포함하지 않았다.

50명 REST/WS 측정 뒤 소유 fixture ID/Redis family 정리를 완료했다. 지연 목표 미달 원인 분석/개선, AI queue age·실제 모델 자원 측정, 격리 DB의 암호화 백업/최신 삭제 ledger 복원·파생 상태 재생성 차단, 의존성 차단 해소와 전체 회귀/최종 runbook·필수 Linux CI·PR/develop 병합이 남아 있다. 완료되지 않은 작업·TUT-104 마일스톤은 완료 처리하지 않는다. 개인정보 정책의 내용 확정과 PR 병합/단계 전체 완료는 구분한다.
