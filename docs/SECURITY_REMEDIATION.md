# TUT-99 의존성·컨테이너 취약점 검토 계약

2026-12-07 사용자 승인 후 같은 Trixie OS의 Neo4j OpenSSL3.5.10 세 패키지 패치, 보안 검사기 복구·원본 재검사와 격리 AI 후보 평가를 진행했다. 최신 범위·근거·기능/보안 결과는 [후속 검증](SECURITY_FOLLOWUP_20261207.md)을 따른다. 제품 AI/PG의 OS major와 원본 볼륨은 유지하며 이전 검사 결과를 새 이미지의 통과 근거로 사용하지 않는다.

## 2026-12-04 실행 이미지 최소화 후 재검사

[판정 계약](SECURITY_ASSESSMENT.md)에 따라 backend의 미사용 curl/libcurl4와 PG의 빌드용 gnupg/gpg/gpg-wks-client/gpg-wks-server/libsqlite3-0를 제거했다. purge 모의 목록을 정확히2/5개로 검증하며 autoremove하지 않는다. Python SQLite 확장의 동적 링크는 별개이므로 AI 이미지에서는 해당 기능을 유지한다. 기존 Java21/PG17/pgvector와 원본 볼륨/비밀값은 유지했다.

[런타임 파일 근거](../verification/runtime-minimal-20261204.json)에서 고정 베이스 대비 Java112/PG1121파일의 hash가 동일하고 native 의존성의 추가 누락이 없다. native/환경/인증/채팅/AI/Vector RAG6명령은434.828초 모두 PASS다. 새 [원본 r5](../verification/security-scan-20261204-r5.json)는9서비스 전체 coverage_complete=true, High534/Critical26(직전569/38), 합계560tuple(직전607)이다. backend42/8, PG111/6으로 감소했으며 다른 대상은 같은 H/C다. raw security_pass=false를 유지한다. 최신 상세 근거·별도 공급자 판정/기능 CI는 [진행 기록](PHASE_12_REPORT.md)을 따른다. 이전 r4와 그 판정은 당시 이미지의 이력으로 보존한다.

[공급자 판정 r2](../verification/vendor-assessment-20261204-r2.json)는560tuple 전부 대조했고, 수정/조건 false79개·공급자 affected/open461개·unresolved20개다. raw/assessed 게이트 모두false이며 잔여481개를 차단한다. 삭제된 curl 항목에는 이전 조건 false32개도 있었으므로 원본47개 감소와 차단15개 감소를 구분한다. Ubuntu inventory·실제/취약 메타데이터 대조와 전후 현재 이미지/입력 hash도 일치했다. no-dsa/개발 전용을 이유로 자동 예외 처리하지 않는다.

## 2026-12-04 추가 패치와 공급자 근거 판정

이전 수동 근거는 당시 이미지에 한정된 이력이다. 추가 패치 후의 현재 판정은 [별도 계약](SECURITY_ASSESSMENT.md), [원본 r4](../verification/security-scan-20261204-r4.json)와 새 assessment를 따른다. 기존 raw/수동 근거 파일은 보존하며 다른 이미지에 그대로 적용하지 않는다.

backend의 JDK21/JRE21 양쪽에 Ubuntu OpenSSL/libssl3 3.0.2-0ubuntu1.31을 정확히 적용했다. [USN-9466-1](https://ubuntu.com/security/notices/USN-9466-1)의 Jammy source/fix와 세 CVE만 대조한다. Neo4j5.26 동일 digest는 libc6-dev/linux-libc-dev만 제거하는 로컬 Dockerfile로 빌드한다. purge 예정 목록이 정확히 두 패키지인지 먼저 확인하고 autoremove하지 않는다. 실제 GraphRAG/Neo4j 중단·복구/UI 회귀를 통과했고 기존 서버/JRE/데이터 볼륨은 유지했다.

상태 변경 회귀를 모두 끝낸 뒤 11:48~11:57 KST 전체 원본 검사를 실행했다. 9서비스/고유8이미지+Windows frontend dev59개, 입력/이미지 hash·DB 유효성/필터 계약이 일치해 coverage_complete=true다. Neo4j는 artefact351→349, High246→108, Critical20→0이며 불필요한 개발 파일 제거로 High138/Critical20 일치 항목이 줄었다. 다른 대상의 High/Critical 집계는 직전과 같다. 전체 원본 High/Critical tuple은765→607이며 중복 이미지/CPE를 포함하므로 고유 CVE 수가 아니다. security_pass=false를 유지한다.

실제 프로세스의 제한된 [동적 라이브러리 경로 기록](../verification/runtime-review-20261204.json)과 PostgreSQL 연결/고정 PDF parser child 소스도 확인했다. 매핑 부재나 문자열 검색은 정적 링크·나중 로드·실행하지 않은 경로의 부재를 증명하지 않는다. glibc/SQLite/OpenSSL의 남은 공급자 취약 판정을 이 자료로 예외 처리하지 않는다.

원본 검사와 별도인 scripts/assess-security.py는 공식 Debian Tracker/Canonical OVAL·USN, 실제 dpkg source/version·소유권·패키지 MD5/파일 SHA256, 관련 라이브러리 수정 버전까지 연결한다. 최대72시간·현재 이미지·원본 hash와 Ubuntu inventory/positive control을 요구한다. unsupported/오류/누락/no-dsa는 통과시키지 않는다. 필수 CI는 기존 범위8개와 판정 거절18개 시험을 함께 실행한다. [최종 판정 기록](../verification/vendor-assessment-20261204.json)은607 tuple 전부 수집 완료, 수정/조건 false111개·affected466개·unresolved30개다. raw/assessed 게이트 모두false이며 원본을 필터링하지 않는다. 최신 검증/장애 이력은 [12단계 보고](PHASE_12_REPORT.md)에 기록한다.

## 작업 중단·재개 지점

2026-12-04 사용자가 명시적으로 진행을 요청해 재개했다. Docker 엔진을 기동하고 기존 볼륨9서비스 healthy·필수 모듈/역할을 확인했다. Docker 이미지 저장소 이름이 비어 있는 행에서 보고서 이름 충돌 가능성을 발견해 service 이름 fallback·9서비스 inventory/고유 보고서명 검증·coverage manifest를 추가하고 재검사한다. 빌드 중/이름 누락 상태의 중간 보고서는 최종 검사로 사용하지 않는다.

전일 사용자의 “내일 할게” 요청으로 중단했으며, 위 명시적 재개 요청 이후에만 작업을 계속했다. TUT-99와12단계를 완료 처리하지 않는다.

확인된 중간 결과: Tomcat11.0.29 잠금/SHA256 갱신 후 Java21 build/test, TypeScript6.0.3 타입/production build 및 dev 포함 source SBOM59개·High/Critical0, Redis8.12 양방향 AOF/RDB/JSON/Search/Streams 호환성과 scratch 정리를 통과했다. all-patched-build.log의 마지막 기록은 기존 볼륨을 유지한9서비스 Healthy다. 이는 현재 시점 readiness를 새로 검사한 결과나 전체 보안 게이트 통과를 뜻하지 않는다.

재개 순서는 (1)현재9서비스/이미지 digest와 작업 트리 확인, (2)최종 패치 이미지 전체 SBOM·취약점 재검사, (3)Ubuntu 공식 OVAL/실제 패키지 증거에 따른 항목별 판정과 미해결 공급자 패치 확인, (4)영향 기능 전체 회귀·최신 커밋 CI/초안 PR13 갱신이다. 빌드 중 시작하려던 patched-raw 검사에는 최종 이미지 전부가 포함됐다고 주장하지 않는다. 기존 원본 보고서와 ignored outputs/security의 공급자 자료·중간 로그를 보존한다.

2026-12-03,12단계 진행 중, Java21·개발/검증용 가상 데이터. 기존 PR13/feature/TUT-97-system-verification에서 TUT-99/TUT-102 검토·패치를 이어간다. 실제 학생 운영/출시 승인은 아니다.

## 판정 기준

SHA256 고정 Syft/Grype와 유효한 최신 advisory DB로 실제 이미지 및 프런트엔드 dev 포함 SBOM을 검사한다. 기존 결과는 공급자/배포판 namespace·artifact 종류·버전·위치·CVE별로 분리한다. 같은 라이브러리의 binary CPE와 OS 패키지 항목, 같은 AI 계열 이미지의 중복을 실제 취약점 개수로 합산하지 않는다. 원본 보고서는 유지한다.

패치 가능 항목은 호환 major를 유지하며 의존성/이미지 digest·lock/hash를 함께 갱신하고 재빌드·재검사한다. OS 보안 패키지 갱신이 필요하면 정확한 버전/공식 배포 근거와 빌드 입력을 고정한다. 기존 PostgreSQL17/pgvector 데이터·Redis JSON/Query Engine·Neo4j5.26·모델 파일/볼륨을 유지하며 다른 프로젝트 데이터나 볼륨을 초기화하지 않는다.

비적용 판정은 구체적인 CVE·artifact purl/버전/파일 위치와 공급자 공지·실제 설정/코드/패키지 증거를 연결하고 확인일·재검토 기한을 기록한다. 공급자 backport/영향 버전 불일치·취약 코드 부재/실행 조건 부재는 증거가 있을 때만 판정한다. 네트워크 비공개/비root/개발 전용이라는 사실만으로 비적용 처리하지 않는다. fix-state(not-fixed/wont-fix)나 심각도·패키지 종류를 통째로 무시하지 않는다. 근거 불충분 항목은 unresolved로 남기고 검사는 실패한다.

스캐너/DB 갱신 실패·범위 누락은 통과가 아니다. 판정 자료는 유효기간·정확한 현재 artifact 일치 여부를 검사하고 만료/버전 변경 시 다시 차단한다. Critical/적용 가능한 High가 남아 있으면 TUT-99와12단계 최종 마일스톤을 완료 처리하지 않는다. 중간 패치/기능 CI 성공과 보안 게이트 해소를 구분한다.

## 실행·검증 순서

확인된 변경 후보: Tomcat embed core/el/websocket11.0.29을 같은 Boot4.0.10 계열의 명시 constraint로 정렬한다. Java21 build/runtime·Node24·Neo4j5.26 공식 최신 digest를 함께 고정한다. Nginx는 공급자 레지스트리 이전 공지에 따라 nginxinc 경로에서 nginx/nginx-unprivileged:1.30.8-alpine으로 이동한다. TypeScript7.0.2 네이티브 바이너리의 미패치 Go 의존성을 제거하기 위해 공식 안정 JS compiler6.0.3을 사용하고 동일 앱/시험 범위의 타입 검사·production build·UI 회귀를 확인한다. TypeScript6 전환은 컴파일 도구 선택이며 React/서비스 API나 Java21 기준은 바꾸지 않는다. Nginx/TypeScript 변경은 실제 스캔·호환성 통과 전 완료로 기록하지 않는다.

Redis 후보는 동일 server8.12.0/UID999·JSON/Search 모듈을 포함하는 공식 Alpine 이미지다. 운영 볼륨을 연결하지 않은 nonce label scratch volume에서 기존→후보→기존 AOF/RDB·JSON/Search·Streams pending/claim/ACK round-trip을 검증한 뒤에만 적용한다. 실제 볼륨 소유권은 변경하지 않는다. PostgreSQL의 OS major 변경은 collation/인덱스 영향이 있어 이번에 임의 적용하지 않는다.

Redis round-trip은 INFO/RESP 검색 결과의 검증 파서를 보완한 뒤 최종 통과했다. 서버8.12.0·Search81201/ReJSON81200·UID999가 일치하며 gid만999→1000이다. 기존 데이터는 UID999 소유라 실제 볼륨 chown 없이 적용한다. nonce 표식 자원만 삭제했고 원본 볼륨은 임시 컨테이너에 연결하지 않았다.

기존 Bookworm의 공식 서명 APT 저장소에서 PAM1.5.2-6+deb12u3, zlib1:1.2.13.dfsg-1+deb12u1 후보를 확인했다. AI/PG 이미지는 해당 정확한5패키지 버전만 올리고 OS major/PG17/pgvector0.8.7은 유지한다. APT Release/패키지 SHA256 검증과 정확한 버전 지정으로 입력을 제한한다. OpenSSL3.0.22는 공급자 최신 후보도 같아 임의 수동 재빌드/전체 예외를 하지 않는다. PG의 gosu는 아래 재검사 결과에 따라1.20 공식 소스를 고정 Go 도구로 재빌드한다. x64 환경의 실제 기동/회귀를 검증하며 arm64의 실행 검증을 했다고 주장하지 않는다.

1. 기존 보고서/실제 패키지 inventory/공식 보안 공지를 대조하고 변경 전 증거를 보존한다.
2. Tomcat 및 공식 런타임/빌드 이미지·빌드 도구의 패치 버전/해시를 검증하고 lock을 갱신한다.
3. 실제9서비스를 기존 볼륨으로 재빌드/기동하고 이미지/프런트엔드 SBOM·취약점 검사를 다시 실행한다.
4. Java21·프런트엔드/Python·환경/마이그레이션 및 영향받는 인증/채팅/AI/기억/RAG/UI 회귀를 검증한다. 최신 커밋의 필수 Linux CI·PR/Jira에 결과와 미해결 항목을 기록한다.

근거: [Tomcat11 보안 공지](https://tomcat.apache.org/security-11.html), [Anchore 결과/필터 기준](https://oss.anchore.com/docs/guides/vulnerability/filter-results/), [개발 개인정보 정책](PRIVACY_POLICY.md).

공급자 근거: [Nginx 공식 레지스트리 이전 안내](https://github.com/nginx/docker-nginx-unprivileged#supported-image-registries-and-platforms), [Nginx 보안 버전](https://nginx.org/en/security_advisories.html), [TypeScript6.0.3 안정 릴리스](https://github.com/microsoft/TypeScript/releases/tag/v6.0.3), [TypeScript7 native port 설명](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/).

## 2026-12-04 재검사에서 추가한 수정

공식 Nginx1.30.8 이미지에도 Alpine3.24의 패치 전 BusyBox/OpenSSL/zlib가 남아 있었다. 서명 검증하는 공식 APK 저장소에서 후보를 조회한 뒤 frontend Dockerfile에 busybox/busybox-binsh/ssl_client1.37.0-r32, libcrypto3/libssl3 3.5.10-r0, zlib1.4-r0을 정확히 고정했다. 설치 단계만 root이며 실행은 nginx 사용자다. Redis의 Alpine3.23도 같은 방법으로 busybox 계열1.37.0-r31, libcrypto3/libssl3 3.5.10-r0을 고정한 별도 Dockerfile로 빌드한다. 서로 다른 Alpine minor의 패키지 버전을 섞지 않는다. Redis server8.12.0과 JSON/Search 바이너리는 유지한다. Compose의 두 Redis 서비스는 같은 로컬 패치 이미지를 사용하고, 공식 베이스 digest는 images.lock과 Dockerfile에 유지한다. 정확한 패키지가 저장소에서 사라지면 빌드는 실패하며 임의 최신 버전으로 대체하지 않는다.

gosu1.20 공식 배포 바이너리는 Go1.24.6을 포함해, 배포 바이너리 교체만으로는 Go 취약점이 해소되지 않았다. 같은 공식 소스(commit29b939aa5bd4dc588af765b8248f6e39150d2565, archive SHA256207a2045e890d3ca3326027c5f585733085960b401a49dbc00e3bb628c054cf8)를 공식 Go1.27.4 이미지 digest로 재빌드한다. CGO를 끄고 go.mod/go.sum의 모듈 검증과 readonly build를 사용하며, 자동 toolchain 다운로드는 금지한다. 최종 PostgreSQL에는 gosu만 복사하고 Go 컴파일러/소스를 넣지 않는다. 실제 amd64 바이너리 버전·postgres UID/GID 전환·종료 코드37 전달이 통과했다. PG17/pgvector0.8.7·Bookworm·데이터 볼륨은 유지한다. arm64 실행 검증은 미실행이다. [공식 gosu 빌드 입력](https://github.com/tianon/gosu/blob/1.20/Dockerfile), [공식 Go 배포](https://go.dev/dl/).

최종 SBOM의 Go stdlib는go1.27.4로 식별된다. 소스 아카이브 빌드의 main module(github.com/tianon/gosu) 버전은 Syft에서 UNKNOWN으로 표시되므로 원본을 유지하고, 고정 source commit/archive hash 및 실제 `gosu --version`의1.20 결과를 보충 근거로 사용한다. 이를 모든 Go 의존성/미식별 버전의 안전 증명으로 사용하지 않는다.

검사 설정은 verification/grype.yaml·syft.yaml로 버전 관리한다. 환경변수 GRYPE_*/SYFT_*로 제외 규칙을 주입할 수 없게 하고, dev 의존성 포함·DB hash/72시간 유효기간/업데이트 확인·빈 제외/VEX 목록을 검사한다. Grype 기본 kernel-header 제외도 해제하므로 이전 기본 설정 결과와 단순 증감 비교하지 않는다. 내부 matcher가 배포판 fixed/NAK 등으로 억제한 항목은 ignoredMatches 원본에 포함한다. 보고서의 필터나 DB 검증 설정이 계약과 다르면 실패한다. inventory 누락·중복 서비스·이름 충돌·외부 제외·DB 검증 해제/노후화 거절 시험8개가 통과했다. 실행 이미지/입력 hash가 검사 중 바뀌면 실패하고 전체 검사를 다시 요구한다. coverage_complete는 대상 생성 완료만 뜻하며 security_pass와 구분한다.

## Tomcat 클러스터 항목의 제한된 검토

공식 [CVE-2026-133325 공지](https://tomcat.apache.org/security-11.html)는 TLS1.3/TLS-PSK 클러스터를 대상으로 하며11.0.30은 확인 시점 미출시다. [공식 수정 commit](https://github.com/apache/tomcat/commit/2e6c85ba0937f3dc9877dadd433167fcd45f8dbc)의 취약 코드는 org/apache/catalina/tribes/transport/nio/TlsChannel.java다.

실제 실행 app.jar SHA2560698eaf086fc56a703f8807c5f2d787a35df3ca4bb2db3c8317a11090df9aeea의117개 nested JAR에서 Tribes/HA 클래스가 없고, embed-core11.0.29의 SHA256은45302cad046c8b8c51ba80b34f2a01d1c75a66792587c3ac5e8fda9ff8abf837로 Gradle 검증 입력과 일치했다. 현재 구성의 해당 취약 코드 부재 근거이며 다른 Tomcat 항목/다른 JAR/전체 OS의 안전을 뜻하지 않는다. 2026-12-11 이전 또는 이미지/JAR/실행 설정 변경 시 재검토한다. 이 검토는 원본 finding을 삭제하거나 스캐너 예외를 적용하지 않는다. 자동 비적용 판정/기한 검증은 아직 구현되지 않았으므로 전체 원본 보안 게이트는 보수적으로 유지한다.

## Ubuntu backport의 제한된 대조

[Canonical OVAL](https://ubuntu.com/security/oval)의 jammy CVE feed를 공식 HTTPS에서 확인했다. Last-Modified2026-12-02T12:59:16Z·14,534,381bytes·SHA2568e609cf2719dcb1a15d8bad8cb1d9058109b79de90db459f03ecfa01d2e21aa0이며12월4일 HEAD 메타데이터가 일치했다. CVE-2022-2068의 OVAL dpkg 상태는3.0.2-0ubuntu1.5 미만을 취약 조건으로 지정하고, 관련 object의 변수는 openssl/libssl3다. 실제 이미지의 두 패키지는3.0.2-0ubuntu1.30이고 dpkg의 Debian 버전 비교가 수정 기준 이상임을 확인했다. /usr/bin/openssl의 소유 패키지·MD5와 libcrypto.so.3/libssl.so.3의 dpkg MD5 검증도 일치했다. 소스 OVAL의 nodejs 분기는 해당 backend SBOM에 패키지가 없다. 업스트림 바이너리3.0.2 CPE만으로 backport를 판단할 수 없는 대표 사례다.

이미지 전체 dpkg 검증은 생략된 man/doc 파일을 보고했으므로 전체 패키지 무결성 통과라고 기록하지 않는다. 위 결과는 확인한 실행 파일/공유 라이브러리·단일 CVE 범위다. [제한된 수동 근거](../verification/vendor-evidence-20261204.json)에 정확한 이미지·해시·조건·기한을 기록했지만 스캐너가 이 파일을 예외로 소비하지 않는다. feed72시간 기준은2026-12-05T12:59:16Z 이전 재검토이며, 다른 OpenSSL/curl/OS 항목은 각각 대조해야 한다. 모든 binary CPE나 배포판 not-fixed/wont-fix를 자동 제외하지 않는다.

## 남는 배포판 항목의 우선순위

AI 계열/PG의 대표 Critical 원본은 [glibc CVE-2026-5450](https://security-tracker.debian.org/tracker/CVE-2026-5450)·[SQLite CVE-2025-7458](https://security-tracker.debian.org/tracker/CVE-2025-7458)다. Debian은 확인 시점 Bookworm을 취약 상태/no-dsa(Minor issue)로 기록한다. 업스트림/스캐너 심각도와 공급자 우선순위를 구분하며 no-dsa를 자동 비적용으로 사용하지 않는다. scanf의 특정 형식과 SQLite의 임의 SQL 등 실제 호출 조건을 각 실행 경로/네이티브 의존성에서 입증하는 작업이 남아 있다. OS major 변경·glibc 수동 교체로 이 항목을 급히 제거하지 않는다.

[Kerberos CVE-2024-37371](https://security-tracker.debian.org/tracker/CVE-2024-37371)는 Debian Bookworm1.20.1-2+deb12u2에서 수정됐다는 공급자 근거가 있으나, binary CPE1.20.1은 여전히 원본에 일치한다. 설치된1.20.1-2+deb12u5의 실제 라이브러리 소유권/파일 무결성을 연결해야 하며 공급자 표만으로 모든 Kerberos 항목을 제외하지 않는다. Neo4j의 linux-libc-dev 관련 추가137 High/20 Critical은 기본 kernel-header 제외를 해제해 드러난 범위로, 이전 기본 검사와 단순 비교하지 않는다. 헤더/실행 커널·사용 코드의 관계에 대한 별도 근거를 남겨야 한다. 원본 합계를 고유/실제 악용 가능한 취약점 수로 해석하지 않는다.
