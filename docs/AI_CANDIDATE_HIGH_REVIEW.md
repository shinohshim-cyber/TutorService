# TUT-99 AI 후보 High 공급자·실행 영향 검토

후속 [실제 권한 적용 기록](AI_RUNTIME_HARDENING.md)은 기존 Bookworm 개발 AI3개 대상이다. 아래 Trixie 후보와 당시 권한 관측은 변경하지 않은 이력이며 공급자 미수정61개 차단도 유지한다.

2026-12-07. [후보 통합](AI_CANDIDATE_INTEGRATION.md) 후 사용자 승인으로 production runtime의 raw High62개/고유16 CVE를 검토한다. 대상은 `integration-20261207.json`에 고정된 단일 Trixie 이미지이며 전체9서비스/기존 Critical 평가로 확대하지 않는다. 개발·검증/가상 데이터 전용이다.

## 검토 계약

- 원본 SBOM/보고서 SHA256·이미지 ID·집계·DB72시간·제외 금지 설정을 공개 참조와 대조한다. raw 보고서와 High62 집계는 수정하지 않는다.
- 공식 Debian JSON을 HTTPS로 수집해 수정/조회 시각·SHA256·최대72시간 기한을 기록한다. 정확한 source package/CVE/trixie 항목을 사용한다. open/no-dsa/wont-fix는 차단을 유지한다. sid/forky 수정판을 Trixie에 혼용하지 않는다.
- 기존 `assess-security.py`의 비밀값·프로젝트 volume·네트워크 없는 Probe로 dpkg source/version·패키지 무결성·binary 소유권/파일 hash·같은 source 계열의 버전을 대조한다. installed와 fixed 비교는 이미지의 dpkg가 수행한다. 검증 실패는 unresolved다.
- 단일 후보 검토는 Ubuntu OVAL을 사용하지 않는다. 기존 전체 평가의 만료 문제를 해소했다고 주장하지 않는다.
- UID/capability/no-new-privileges·read-only·설정과 native library/SQLite FTS5 존재를 관측하고, 소스의 외부 프로세스 호출 지점을 검토한다. 완화 조건/정적 호출 부재는 비적용 판정이나 악용 불가능의 증명이 아니다. 공격용 입력이나 실제 학생 데이터는 사용하지 않는다.
- 같은 배포판의 실제 미적용 수정판이 확인될 때만 패치 계획/호환성 시험을 별도로 수행한다. 이미 수정된 binary CPE는 파일·패키지 근거로 별도 판정하며 raw에서 지우지 않는다. 제품 후보 채택/원래 서비스 재생성·volume 삭제는 수행하지 않는다.

## 검증과 산출물

새 검토기는 이미지/원본 참조 불일치·변조·누락·만료·불완전 수집을 거절한다. 기존 보안 거절 시험과 새 단일 후보 경계 시험을 실행한다. runtime/앱/패키지가 바뀌지 않으면 이미 통과한 로컬9명령을 반복하지 않고 최신 커밋의 필수 CI를 확인한다.

공개 결과에는 raw/별도 판정·CVE/출처/고정 이미지·실제 관측·입력/원본 hash·남은 차단을 보존한다. 원본 feed와 상세 파일 근거는 ignored outputs에 보관한다. TUT-99/PR16은 차단이 남으면 진행 중/초안/미병합을 유지한다.

## 실제 결과

[공개 판정/파일 근거](../verification/ai-base-candidate/high-review-20261207.json)와 원본 `outputs/security/ai-high-review-20261207-r2`에62개 전부를 보존했다. raw는High62/Critical0 그대로이며 별도 판정은 **수정 검증1 / 공급자 미수정61 / 미확인0**이다. 16개 CVE 중 gzip1개만 수정 상태를 확인했고 나머지15개 CVE는 차단이다. 수집은 완료했으나 보안 게이트 실패로 exit1이며 통과로 기록하지 않는다. 새38개 전체 보안 단위시험은 PASS다.

| source | raw 일치 수 / CVE 수 | 관측과 판정 |
| --- | --- | --- |
| util-linux | 40 /4 | mount hook/nsenter/cgroup·fstab/subdir 등 특권·로컬 조건. Trixie open/no-dsa 유지 |
| gcc-14 | 8 /2 | libgcc/stdlib 실제 소유권·MD5/SHA256/source version 연결. native C++ 라이브러리 로드 관측, 취약 함수 호출 여부 미확정 |
| ncurses | 4 /1 | infocmp 파서 결함. 직접 CLI 호출 부재만으로 비적용 처리하지 않음 |
| sqlite3 | 3 /3 | SQLite3.46.1, FTS5 및 session extension 활성 확인. PG 사용만으로 무시하지 않음 |
| perl | 2 /2 | POD/Archive::Tar의 공격자 입력 조건. 앱의 직접 Perl 호출은 정적 검색에서 발견되지 않았으나 의존성 전체 경로는 미입증 |
| glibc | 2 /1 | gettext 환경/카탈로그 조건. libc 실제 로드, 공급자 미수정 유지 |
| acl | 2 /2 | 특권 ACL 호출·경로/symlink 경합. 실제 악용 불가능으로 판정하지 않음 |
| gzip | 1 /1 | `/usr/bin/gzip` 소유권·MD5/SHA256과 source1.13-1+deb13u1·계열 무결성/수정 버전 확인 |

gzip의 [Debian 수정 상태](https://security-tracker.debian.org/tracker/CVE-2026-41992)와 달리 binary CPE는 upstream1.13 문자열로 raw High를 보고한다. 실제 설치 패키지는 수정판이다. 누락된 `/usr/share/info/gzip.info.gz`는 [공식 파일 목록](https://packages.debian.org/trixie/amd64/gzip/filelist)의 Info 문서다. 정확한 이 파일의 **누락만** 별도 집계하도록 근거 정책을 보완했으며 변경된 문서/다른 Info 파일/실행 파일·라이브러리는 거절한다. 실행 파일 검증은 그대로 필수다. GCC source artefact2개도 보고된 모든 library의 실제 소유권과 정확한 source/version/계열 무결성을 요구해 연결했다. 첫 수집의 미확인3개와 당시 소스를 r1에 보존하고 새 r2 결과와 구분했다.

서명 검증 `apt-get update`와 `apt-cache policy`를 별도 nonce 컨테이너의 tmpfs 목록에서 수행했다. 관련21개 binary package의 installed/candidate가 모두 같았다. source/Signed-By·InRelease hash·정책 로그를 `outputs/security/ai-high-apt-20261207`에 보존했으며 패키지는 설치하지 않았다. util-linux2.41.5-0+deb13u1·gcc14.2.0-19·glibc2.41-12+deb13u5·SQLite3.46.1-7+deb13u2 등에서 같은 Trixie 채널의 적용 가능한 추가 수정판은 관측되지 않았다. unstable/forky 패키지 혼용·수동 libc/SQLite 교체는 하지 않았다.

## 실행 영향과 남은 작업

first-party `ai-service/app`의 프로세스 호출 검색에서는 `services/rag.py:22`의 고정 Python parser 실행이 확인됐다. 요청 DTO는 JSON stdin이며 명령 인자로 사용하지 않는다. 이 관측은 third-party/native 전체 호출 경로·동적 실행·취약 함수 부재의 증명이 아니다. SQLite/C++/libc는 실제 로드돼 제거만으로 해결할 대상으로 취급하지 않았다.

이전 후보의 AI3개 컨테이너 설정은 UID10001:10001·read-only·privileged=false지만 `cap_drop`/`security_opt`가 명시되지 않았다. **Probe의 cap-drop ALL/CapEff0은 시험용 격리 조건으로 실제 AI 서비스의 권한이라고 주장하지 않는다.** 정지된 후보 설정을 읽은 것이며 실제 서비스 프로세스의 NoNewPrivs를 측정하지 않았다. [Docker의 권한 제한 옵션](https://docs.docker.com/reference/cli/docker/container/run/)을 적용한 별도 통합 검증이 다음 보완 작업이다. 현 검토에서는 Compose나 실제 서비스 설정을 바꾸지 않았다. 이 설정 보완도 공급자 미수정61개를 자동 면제하지 않는다.

이미지/앱/runtime·기존9서비스·제품 Bookworm AI·원본 volume/비밀값은 변경하지 않았다. 로컬 기존9통합 명령은 반복하지 않았으며 최신 head의 필수 Linux CI 결과는 PR16/Jira에 기록한다. 새 공개 입력/참조를 포함해8개 무결성 검증을 수행한다. 원래 전체 raw High498/Critical26 및 Ubuntu OVAL 만료·기존 Critical/High 판정·실제 모델 부하·삭제/백업 복원·후보 채택은 미완료다. 실제 학생 운영 승인·TUT-99 완료·PR 병합을 주장하지 않는다.

변경 파일은 `scripts/review-ai-candidate-high.py`, `scripts/assess-security.py`, `scripts/tests/test_security_candidate_review.py`, `scripts/verify-security-evidence.py`, 공개 결과 JSON 및 README/TASKS/TEST_PLAN/LOCAL_SETUP/SECURITY_ASSESSMENT/SECURITY_FOLLOWUP_20261207/PHASE_12_REPORT와 이 문서다.
