# TUT-99 공급자 근거 기반 잔여 항목 판정

2026-12-07 후속 검증·같은 OS의 Neo4j OpenSSL 수정과 격리 AI 베이스 후보 결과는 [최신 기록](SECURITY_FOLLOWUP_20261207.md)을 따른다. 아래12월4일 판정은 당시 이미지/자료의 이력이며 새 이미지나 만료된 공급자 자료에 자동 승계하지 않는다.

2026-12-04, Java21·개발 검증/가상 데이터. [원본 검사 계약](SECURITY_REMEDIATION.md)에 따라 수행한다. raw SBOM/Grype/coverage/security_pass는 수정하지 않는다. 별도 assessment는 특정 이미지/CVE/artifact의 근거를 추가하며 미확인·만료·불일치·오류는 unresolved다. 모든 Critical/High의 근거가 충족되기 전 완료/병합하지 않는다.

## 입력과 실행 경계

실제9서비스의 이미지 ID가 원본 검사 inventory와 같고 원본 보고서 SHA256·advisory DB72시간이 유효해야 한다. 공급자 HTTPS 자료는 다운로드 시각·내용 SHA256·수정/생성 시각을 보존한다. 기한은 최대72시간이며 공급자 자료가 더 오래됐거나 조건/버전을 해석하지 못하면 자동 인정하지 않는다. 입력을 찾지 못한 경우 통과하지 않는다.

운영 컨테이너에서 도구를 설치하거나 패키지/DB/모델/볼륨을 변경하지 않는다. 이미지 파일시스템은 비밀값·볼륨을 주입하지 않고 생성한 nonce 전용 일회용 컨테이너에서 export한다. OpenSCAP 검증기는 공식 서명 APT의 정확한 버전·베이스 digest로 별도 빌드한다. 평가 컨테이너는 네트워크 없음/권한 제거/읽기 전용 root·입력과 별도 결과 디렉터리/자원 상한을 사용한다. Docker socket을 검증기에 마운트하지 않는다. 정리는 생성 nonce/표식의 정확한 컨테이너만 대상으로 하며 원본 서비스/볼륨은 정리 대상이 아니다.

## Ubuntu

Canonical jammy CVE OVAL을 보존하고 공식 OpenSCAP의 offline root 평가를 사용한다. Ubuntu22.04 inventory definition이 true여야 해당 결과를 사용한다. 정확한 CVE definition과 모든 관련 조건이 false인 경우만 공급자 조건상 비적용 후보로 기록한다. true는 affected, unknown/error/not evaluated/누락/다른 OS는 unresolved다. custom OVAL 버전/조건 평가기를 만들지 않는다. CVE가 feed에 없다는 사실로 비적용을 주장하지 않는다. 실행 파일의 패키지 소유권/버전·MD5/SHA256을 함께 확인한다.

## Debian

2026-12-07 [후보 High 검토](AI_CANDIDATE_HIGH_REVIEW.md)에서 GNU Info 문서 `/usr/share/info/gzip.info.gz`의 **누락만** 문서 누락으로 별도 집계한다. [Debian gzip 파일 목록](https://packages.debian.org/trixie/amd64/gzip/filelist)과 실제 dpkg manifest를 연결한다. 변경된 Info 파일·다른 Info 경로·gzip 실행 파일/라이브러리의 누락·변경은 거절하며 binary MD5/SHA256·source version·계열 무결성을 계속 요구한다. `/usr/share/info` 전체 제외나 raw Grype ignore가 아니다.

같은 검토기의 ELF 기반 deb source artefact는 설치 binary package명이 없더라도 보고된 모든 파일의 실제 dpkg 소유권·MD5/SHA256과 동일 source/version·전체 source 계열 무결성을 검증한 경우만 source metadata에 연결한다. source/version이 다르거나 파일/계열 근거가 부족하면 unresolved이며 공급자 open 상태를 비적용으로 바꾸지 않는다.

Debian Security Tracker JSON의 정확한 source package/CVE/release 항목을 실제 dpkg source:Version과 대조한다. epoch/tilde/배포판 suffix 비교는 해당 불변 이미지의 dpkg --compare-versions가 수행한다. resolved와 검증 가능한 fixed_version만 version-fixed 후보로 인정한다. open/undetermined/no-dsa/wont-fix는 자동 예외가 아니다. 공급자가 취약으로 기록한 경우 affected-package이며 현재 앱에서의 악용 가능성을 별도로 입증하지 않은 상태다.

binary CPE는 정확한 실제 파일의 dpkg 소유 package/source와 무결성이 연결돼야 한다. package DB 버전만 확인하거나 binary라는 이유로 전체를 제외하지 않는다. .deb 항목도 실제 package/source version이 일치해야 한다. 패키지 무결성은 누락된 man/doc만 별도로 집계하고, 실행 파일/라이브러리/설정 변경·그 외 누락은 unresolved다. 파일 내용은 수집하지 않고 경로·hash·패키지 메타데이터만 남긴다.

공식 [Lintian 문서](https://lintian.debian.org/manual/index.html)에 따른 `/usr/share/lintian/overrides/패키지명`의 누락도 패키징 검사 메타데이터로 별도 집계한다. 변경된 파일은 경로와 무관하게 거절하며, 이 세부 경로 외 `/usr/share` 전체나 실행 코드·설정의 누락은 허용하지 않는다. binary 자체의 MD5/SHA256 검증은 항상 별도로 요구한다.

## 추가 패치 계약

공식 [USN-9466-1](https://ubuntu.com/security/notices/USN-9466-1)(2026-12-03)과 서명 APT 후보를 확인했다. backend의 JDK21 빌드/JRE 실행 단계에서 openssl/libssl3를3.0.2-0ubuntu1.31로 정확히 올린다. Canonical CVE 페이지/12월2일 OVAL보다 새로운 공지이므로 이전 OVAL의 true와 최신 공지의 수정 상태를 함께 기록한다. 공지의 정확한 CVE/source package/release/수정 버전·본문 hash·기한과 실제 파일 무결성이 연결된 경우에만 개별 수정 판정을 허용한다.

Neo4j5.26 동일 베이스의 purge 모의 실행 결과 libc6-dev/linux-libc-dev 두 개발 패키지만 제거 대상임을 확인했다. 새 이미지에서 제거 예정 목록을 정확히 검증한 뒤 이 두 패키지만 제거한다. autoremove/OS major/JRE/서버 버전/기존 데이터 볼륨 변경은 하지 않는다. 현재 서비스는 C/커널 모듈을 런타임 빌드하지 않으며 Java/Cypher 실행과 기존 GraphRAG·장애 복구를 실제 검증한다. 헤더 CVE를 ignore하는 대신 불필요한 개발 파일을 실행 이미지에서 제거한다.

## 검증·보고

### 2026-12-04 잔여 항목의 실행 이미지 최소화

공식 Debian Tracker를 다시 확인한 결과 Bookworm의 glibc CVE-2026-5450/SQLite CVE-2025-7458 수정판은 없고 no-dsa 상태다. OS major 변경이나 glibc 수동 교체는 하지 않는다. PostgreSQL 이미지의 libsqlite3-0 역의존성은 빌드 시 서명 확인용 gpg이며 서버 실행 의존성이 아닌지 추가 확인한다. 제거 모의 실행은 gnupg/gpg/gpg-wks-client/gpg-wks-server/libsqlite3-0 정확히 다섯 패키지다. PostgreSQL17/pgvector·실제 native 의존성·환경/인증/AI/기억/RAG 회귀가 통과해야 적용한다. Python의 SQLite 확장 의존성은 별개이므로 AI 이미지의 libsqlite3-0를 같은 이유로 제거하지 않는다.

backend 실행 이미지의 curl/libcurl4 모의 제거는 정확히 두 패키지다. 앱은 Java HTTP 클라이언트·bash TCP healthcheck를 사용하며 curl 외부 프로세스 호출은 없다. 실제 JRE native 라이브러리/인증·채팅·AI 경로를 확인한 뒤 실행 단계에서만 제거한다. JDK 빌드의 다운로드 도구와 CA/인증서·OpenSSL은 유지한다. 두 변경 모두 purge 예정 목록을 먼저 검증하고 autoremove/원본 볼륨 변경을 금지한다. raw 결과 감소는 실제 파일 제거로 검증하며 ignore/VEX로 대체하지 않는다.

`verify-runtime-minimal.py`를 로컬/필수 Linux CI에 추가한다. nonce 격리 컨테이너에서 고정 베이스와 후보 이미지의 Java/PG17 파일 전체 hash를 대조하고 제거 대상의 패키지/파일 부재·PG native 의존성 누락 없음·Java 주요 native 의존성을 검사한다. 베이스 JRE에 이미 없는 X11/오디오 라이브러리는 전후 동일한 제한으로 기록하며 GUI 동작을 검증했다고 주장하지 않는다. AI의 `_sqlite3` import도 유지 여부를 확인한다. 검증기는 원본 데이터/서비스 자격정보를 읽지 않는다.

조사 근거: [공식 PostgreSQL17 이미지의 GPG 사용](https://github.com/docker-library/postgres/blob/master/17/bookworm/Dockerfile), [Temurin21 JRE 베이스의 도구/인증서 구성](https://github.com/adoptium/containers/blob/main/21/jre/ubuntu/jammy/Dockerfile), [Python3.12 SQLite 모듈](https://docs.python.org/3.12/library/sqlite3.html). 공급자 소스 설명만으로 제거하지 않고 실제 고정 이미지의 역의존성·파일/native 대조 및 서비스 회귀 결과를 함께 요구한다.

대형 OVAL 전체 평가 대신 정확한 CVE와 Ubuntu inventory definition의 모든 참조를 닫힌 집합으로 수집하고 원본 XML의 byte slice를 복사한다. 조건/상태/비교 연산을 수정하지 않는다. 원본·부분집합 hash와 보존 ID를 남기며 DTD·누락/중복 참조는 거절한다. 패키지 이외 host 조건은 자동 비적용 판정에 쓰지 않는다. 별도 임시 root의 OpenSSL 버전 메타데이터만 과거 취약 버전으로 바꾼 positive control이 true여야 실제 이미지의 false 결과를 인정한다. 원본 export/이미지는 수정하지 않는다.

단일 바이너리의 버전만 새로워진 부분 업그레이드를 거절하기 위해 동일 source package의 설치된 라이브러리도 무결성과 수정 버전을 검사한다. hold/broken dpkg 상태도 자동 판정하지 않는다. 최신 USN은 검토된 본문 hash·정확한 세 CVE·배포판/source/fix·기한·기존 OVAL hash가 모두 맞을 때만 보충하며 이전 OVAL 결과를 보존한다.

만료·다른 이미지/OS·원본 hash 변경·미지원 결과·패키지/파일 무결성 불일치·version-fixed 근거 없는 no-dsa를 거절하는 단위시험을 추가한다. 실제 이미지와 공식 자료의 통합 실행 결과·범위/미확인 항목·도구 한계를 보고한다. 대상 이미지/업무 코드가 바뀌지 않으면 기능 회귀 전체를 로컬에서 반복하지 않으며 새 커밋의 필수 Linux CI를 확인한다. assessment 집계는 raw와 나란히 기록하고 자동 Grype ignore/VEX를 생성하지 않는다.

근거: [Canonical OVAL](https://ubuntu.com/security/oval), [OpenSCAP offline root 도구](https://github.com/OpenSCAP/openscap/blob/maint-1.3/utils/oscap-chroot), [Debian Security Tracker](https://security-tracker.debian.org/tracker/).
