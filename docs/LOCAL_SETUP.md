# 로컬 개발 환경 준비

AI3개 권한 적용/검증은 [실제 적용 계약](AI_RUNTIME_HARDENING.md)을 따른다. `python scripts/apply-ai-hardening.py --apply`는 기존9개 healthy·작업0·고정 image를 확인한 뒤 진입을 잠시 중지하고 AI3개만 재생성해9개 통합 명령을 실행한다. 기존6개 컨테이너·모든 image/volume을 보존한다. 강제 종료 시 출력된 manifest로 `python scripts/apply-ai-hardening.py --recover outputs/ai-hardening/<nonce>/manifest.json`을 실행하며 복구도 작업0과 리소스 일치를 요구한다. `python scripts/verify-ai-hardening.py`는 현재 실제 PID1/exec/child 권한을 읽고 자체 진단을 수행한다. 보안 단위시험44개, 공개 입력/참조10개와 필수 CI를 확인한다. volume 정리·OS/image 전환 명령은 포함하지 않는다.

후보 raw High의 공급자/실제 파일 검토는 `python scripts/review-ai-candidate-high.py --label ai-high-review-<고유이름>`으로 실행한다. [범위/판정 계약](AI_CANDIDATE_HIGH_REVIEW.md)과 공개 단일 후보 참조·보존된 원본 SBOM/report를 요구한다. 새 label은 기존 결과를 덮어쓰지 않으며 공급자 자료를 조회하고 비밀값/프로젝트 volume/네트워크 없는 Probe에서 파일을 확인한다. 차단이 남으면 수집 완료 후에도 exit1이다. `python -m unittest discover -s scripts/tests -p 'test_security_*.py' -v`의38시험과 `python scripts/verify-security-evidence.py`의8개 입력/참조 검증을 구분한다.

AI 후보의 별도 실제 통합은 [격리 실행/복구 계약](AI_CANDIDATE_INTEGRATION.md)을 따른다. `docker build --target runtime -f verification/ai-base-candidate/Dockerfile -t tutorservice-verification-ai-trixie:runtime ai-service` 후 `python scripts/verify-ai-candidate.py --image tutorservice-verification-ai-trixie:runtime`을 실행한다. 새 자격정보/volume을 사용하며 기존9서비스를 잠시 중지했다가 같은 ID로 복구한다. 강제 종료 시 출력된 manifest로 `python scripts/verify-ai-candidate.py --recover outputs/ai-candidate/<nonce>/manifest.json`을 실행한다. 후보 자원은 정지 상태로 보존하며 제품 AI 전환/보안 통과로 해석하지 않는다. 공개 근거/입력 hash는 `python scripts/verify-security-evidence.py`로 확인한다.

보안 검사 도구는 저장소 루트 기준 ignored .tools/security/grype-db에 advisory DB를 저장하고, 자식 프로세스 TEMP/TMP/TMPDIR만 .tools/security/tmp로 고정한다. 시스템 C: 캐시나 기존 보고서를 삭제하지 않는다. 도구 실패 시 해당 label 폴더의 scanner-error.log에서 도구 이름/exit code/상세 오류를 확인한다. 실행 이미지 ID를 로컬 저장소에서 조회할 수 없는 경우 컨테이너가 healthy여도 검사를 중단하며, 볼륨을 보존한 이미지 복구·환경/기억 검증 후 새 label로 재실행한다. DB72시간/업데이트·hash 검증과 제외 금지는 유지한다.

TUT-99 실행 이미지 최소화에서는 backend의 curl/libcurl4와 PostgreSQL의 GPG/SQLite 다섯 패키지를 제거한다. 원본 데이터·JDK21/PG17/pgvector·AI Python SQLite는 유지한다. Compose `--build` 후 `python scripts/verify-runtime-minimal.py`로 베이스와 런타임 파일/의존성을 대조한다. 필요한 고정 베이스가 로컬에 없으면 해당 digest만 pull하므로 첫 검증에는 네트워크가 필요하다. 세부 범위·결과는 [보안 판정 계약](SECURITY_ASSESSMENT.md)과 [진행 기록](PHASE_12_REPORT.md)을 따른다.

12단계는 [개발 전용 정책](PRIVACY_POLICY.md)에 따라 가상 데이터만 사용한다. Compose와 V1~11/graph schema를 준비한 뒤 `python scripts/verify-source-security.py`, `python scripts/verify-ui.py`, `python scripts/verify-performance.py`를 순차 실행한다. 부하 시험은 본 프로젝트에 소유 가상50명/25방을 생성해 실제 로그인·REST·WS를 측정하며 다른 테스트/사용자 요청과 동시에 실행하지 않는다. 전용 소유 ID manifest/측정값은 ignored outputs/performance에 저장한다. 실패 후 manifest가 남으면 소유 ID·prefix를 검증해 복구하고 새 실행 전에 상태를 확인한다. 원본 DB/다른 프로젝트 볼륨을 초기화하지 않는다.

의존성 검사는 `python scripts/install-verification-tools.py`로 공식 SHA256 고정 도구를 설치하고 `python scripts/scan-dependencies.py`로 실제 이미지/source의 SBOM과 취약점을 outputs/security에 저장한다. Docker 접근과 advisory DB 다운로드가 필요하다. High/Critical 발견 또는 도구/DB 오류는 실패이며 개발 전용이라는 이유로 통과/무시하지 않는다. `--frontend-only`는 source(dev 포함) 부분 재검사이며 전체 이미지 검사 통과를 의미하지 않는다. 최신 상태와 미실행 항목은 [12단계 진행 기록](PHASE_12_REPORT.md)을 따른다.

TUT-99 패치에서는 PostgreSQL/Redis도 로컬 Dockerfile로 빌드하므로 최초 기동·이미지 수정 뒤에는 위 Compose 명령의 `--build`를 사용한다. PostgreSQL17/Redis8.12·기존 볼륨은 유지한다. 공식 digest·정확한 OS 패키지 버전·gosu 소스/Go 도구 입력은 [보안 패치 기록](SECURITY_REMEDIATION.md)을 따른다. `python scripts/verify-redis-image-compat.py`는 빌드된 `tutorservice-redis:8.12.0-security`의 실제 image ID를 고정하고 nonce 전용 scratch volume에서 왕복 검증·정리한다. 원본 프로젝트 볼륨을 이 시험에 연결하지 않는다.

이미 가동 중인 DB/Redis 컨테이너를 교체하는 유지보수에서는 애플리케이션 연결도 갱신한다. `docker compose --env-file .env -f infra/compose.yml restart backend ai-service ai-worker memory-worker` 후 `docker compose --env-file .env -f infra/compose.yml up -d --wait --wait-timeout 180`와 환경/기억 검증을 수행한다. TUT-99 로컬 교체 직후 readiness503을 관찰했으므로 컨테이너 health의 유예 상태만으로 성공 처리하지 않는다. 무중단 교체·자동 연결 회복의 보장이 아니며 볼륨 삭제 명령을 사용하지 않는다.

재검사는 `python scripts/scan-dependencies.py --label 검사용-영문숫자`처럼 소문자 영문·숫자·하이픈40자 이내의 고유 label을 사용한다. 예: `--label final-20261204-r3`. `--only`/`--frontend-only` 결과는 부분 검사다. 전체 실행9서비스/고유 이미지·프런트엔드 dev 포함 범위와 manifest의 coverage_complete/security_pass를 함께 확인한다. 검사 설정·DB72시간/업데이트·원본 결과·입력/보고서 hash를 보존하고, 검사 도중 이미지가 바뀌면 다시 실행한다. 검사기 거절 시험은 `python -m unittest discover -s scripts/tests -p 'test_security_*.py' -v`다.

2026-12-04 추가 패치부터 Neo4j도 동일5.26 digest의 로컬 Dockerfile로 빌드하며 개발용 헤더 두 패키지만 제거한다. backend는 Java21을 유지하고 빌드/실행 양쪽 OpenSSL을 Ubuntu 수정판으로 고정한다. 원본 볼륨은 유지한다. [공급자 판정 계약](SECURITY_ASSESSMENT.md)에 따라 원본 검사와 별도의 근거를 수집한다.

```powershell
docker build -t tutorservice-openscap:1.4.2 verification/openscap
python scripts/assess-security.py --scan-dir outputs/security/vendor-final-20261204 --reference verification/security-scan-20261204-r4.json --label vendor-review-new
```

위 예시는 해당 날짜의 보존된 raw 보고서/SBOM과 정확히 같은 이미지에만 유효하다. 이후에는 새 전체 검사의 hash·inventory를 검토해 새로운 reference를 준비한다. 만료된 공급자 자료/DB, 다른 이미지, 누락된 원본은 거절한다. 원본 검사와 assessment 모두 상태를 바꾸는 기능 회귀/서비스 재시작과 동시에 실행하지 않는다. 수집 완료와 보안 통과를 구분하며 unresolved/affected가 남으면 exit1이다. OpenSCAP은 별도 네트워크 없는 자원 제한 컨테이너에서 이미지 export만 읽고 실제 데이터/비밀값을 받지 않는다.

11단계 UI 검증은 저장소 루트에서 `npm --prefix frontend ci` 후 `python scripts/verify-ui.py`다. frontend package-lock에 Playwright1.65.2/axe4.14.1을 고정했다. Windows는 기존 Chrome headless를 사용하며 Linux CI는 `cd frontend` 후 `npx playwright install --with-deps chromium`을 적용한다. 기존9서비스·V1~11/graph schema를 먼저 준비한다. 실제 PG/API/역할별 브라우저와 private Ollama fixture를 사용하고 finally에서 소유 가상 데이터/체크포인트·브라우저 자격정보를 정리하고 실제 모델 설정을 복구한다. screenshot/fixture/test-results는 outputs/ui-verification 아래이며 커밋하지 않는다.

10단계는 V1~11과 기존9서비스를 사용한다. neo4j6.4.1 Python driver를 prod/dev SHA256 lock에 고정했다. Compose up 이후 `python scripts/migrate-graph.py`를 실행해 Neo4j V001 constraints/checksum을 명시 적용한다(재적용 가능, checksum 충돌은 거절). `python scripts/verify-graph.py`는 PG/Neo4j 실제 통합과 fixture 모델을, `--live`는 실제 bge-m3/gemma4를 검증한다. 기존 NEO4J_PASSWORD를 ai-service 내부에 전달하며 신규 공개 포트·키는 없다. schema 미적용/Neo4j 장애 때 기존 Vector 검색은 유지된다.

2026-12-03 로컬 메모리 정책: ai-service/ai-worker의 OLLAMA_SERIAL_PATH와 공유 model-lock-data 볼륨으로 Linux flock을 사용한다. 모델 호출 전후 고정 프로젝트 모델을 unload하며 다른 프로젝트 모델 파일을 지우지 않는다. 최초 기동은 Dockerfile의 UID10001 디렉터리를 볼륨에 초기화한다. 단일 Compose 호스트 기준이며 외부 Ollama 클라이언트/다중 호스트의 동시 실행을 제어하지 않는다. `python scripts/verify-model-slot.py`로 두 컨테이너의 배타 실행과 SIGKILL 해제를 확인한다. 메모리가 부족했던 기존 환경은 Docker Desktop이 실행 중인지 먼저 확인하고 볼륨 초기화 없이 재기동한다.

9단계는 Flyway V1~10, 기존9서비스를 사용한다. pypdf7.0.0을 prod/dev SHA256 lock에 추가했다. 전체 Compose build 후 `python scripts/verify-rag.py`는 private 모델 프로토콜 fixture·실제 PG/파서/ACL/장애를 검증하고 finally에서 복구한다. `python scripts/verify-rag.py --live`는 설치된 bge-m3:latest digest79076464…/1024차원과 gemma4:e2b를 실제 평가한다. 로컬 Ollama가 Docker에서 접근 가능해야 한다. 새 공개 포트·비밀키·볼륨은 추가하지 않는다. 임베딩용 RAG_OLLAMA_URL의 기본은 host.docker.internal:11434이며 모델 변경은 별도 프로필 평가가 필요하다.

8단계부터9개 서비스와 Flyway V1~9를 사용한다. 기존 .env는 `./scripts/Initialize-Environment.ps1`로 누락된 AI_MEMORY_WORKER_JWT_KEY만 추가하고 기존 키를 재생성하지 않는다. `docker compose --env-file .env -f infra/compose.yml up -d --build --wait --wait-timeout 240` 후 `python scripts/verify-long-memory.py`를 실행한다. 기존 verify-ai/verify-memory/verify-context는 가상 데이터 수동 claim 중 memory-worker를 중지하고 finally에서 복구한다. 새 검증도 소유 UUID만 정리하며 볼륨 초기화는 하지 않는다. 실제 모델 검증은 별도로 `python scripts/verify-ai.py --live`다.

기준일: 2026-11-27. 작업 추적: [TUT-2](https://gad03302.atlassian.net/browse/TUT-2). 작업 브랜치는 `chore/TUT-2-development-environment`다.

## 확정한 설치 방식

Windows에 Docker Desktop을 설치하고 WSL2 백엔드를 사용한다. 기존 `Ubuntu-24.04` 배포판은 유지한다. 사용자 최종 선택에 따라 Ubuntu 내부에 별도 Docker Engine을 설치하지 않는다.

컨테이너 이미지·볼륨의 디스크는 `D:\Projects\aisource\TutorService\.local-data\docker-desktop`에 두도록 설치 옵션을 지정했다. 이 경로는 Git에서 제외한다. 설치 후 실제 적용 경로를 확인해야 하며 설치 옵션 지정만으로 적용 완료로 간주하지 않는다.

## 실제 확인한 환경

| 항목 | 결과 |
| --- | --- |
| Windows | Windows 10 Pro 22H2, build 19045.6466 |
| Java | Temurin JDK 21.0.13.1+2, 컴파일·실행 검사 통과 |
| WSL | 3.0.5.0, Linux kernel 6.18.58.1-1 |
| Ubuntu | Ubuntu-24.04, WSL version 2, 조회 당시 Stopped |
| CPU | Intel Core i7-4770 3.40GHz |
| 메모리 | 17,097,129,984 bytes, 약 15.9 GiB |
| GPU | Intel HD Graphics 4600, AdapterRAM 1 GiB 보고 |
| 하이퍼바이저 | HypervisorPresent=true |
| CPU 가상화/SLAT CIM 값 | false/false 보고. 기존 WSL2와 하이퍼바이저가 있으므로 이 값만으로 BIOS 가상화 비활성으로 단정하지 않음 |
| C 드라이브 여유 | 조회 당시 약 9.7 GiB |
| D 드라이브 여유 | 조회 당시 약 429.5 GiB |

Windows 일반 실행 계정은 OS 관리자 토큰을 사용하지 않는다. 프로그램 설치 시 별도 Windows 권한 승인이 필요할 수 있다. 자동 재부팅은 수행하지 않는다. 운영체제의 지원·보안 업데이트 상태는 Docker의 숫자 버전 최소 조건과 별도로 점검한다.

## Docker 설치 진행 기록

공식 winget 패키지 `Docker.DockerDesktop` 버전 `4.100.1`을 선택했다. 설치 관리자 SHA256은 `98b24fd6f56313899953ca4d2ed05645d69963b598143b75c6585fa4f7f639b2`이며 winget의 해시 검증을 통과했다.

실행한 설치 옵션:

```powershell
winget install --id Docker.DockerDesktop --exact --version 4.100.1 --source winget --silent --accept-source-agreements --accept-package-agreements --disable-interactivity --override 'install --user --quiet --accept-license --backend=wsl-2 --wsl-default-data-root=D:\Projects\aisource\TutorService\.local-data\docker-desktop'
```

설치 종료 코드 0을 확인했다. 설치 경로는 `C:\Users\human-06\AppData\Local\Programs\DockerDesktop`이며 Docker Desktop 4.100.1, Engine 29.9.3, Compose v5.7.1이 확인되었다. `docker desktop status`는 running, `docker info`의 OSType은 linux다. `docker run --rm hello-world`는 정상 메시지와 종료 코드 0을 반환했다.

실제 가상 디스크 `disk/docker_data.vhdx`, `main/ext4.vhdx`가 지정한 D 드라이브 경로에 생성되었다. 설치 직전의 터미널에는 Docker 자격 증명 도구 경로가 없어 첫 이미지 다운로드가 실패했지만, 작업 프로세스 PATH에 Docker resources/bin을 추가한 뒤 동일 검증에 성공했다. 새 터미널을 열면 설치 시 갱신된 PATH를 사용한다. 이는 Docker 준비 완료이며 전체 1단계 검증과는 구분한다.

## Docker 검증 결과

1. 설치 경로·버전·Engine·Compose 확인 통과
2. WSL2 Linux 엔진 응답 및 running 상태 확인 통과
3. D 드라이브 가상 디스크 생성 확인 통과
4. hello-world 다운로드·컨테이너 실행·자동 제거 확인 통과
5. 기존 Ubuntu를 삭제·재설치·이동하지 않았으며 Ubuntu 내부 Docker Engine 설치 명령은 실행하지 않음

## 프로젝트 실행

저장소 루트에서 새 PowerShell 터미널을 사용한다. Java21, Node24 계열(CI/이미지는24.23.0, 기존 호스트 검증은24.22.1), Python3.12와 Docker Desktop이 필요하다. 로컬 secret은 아래 스크립트가 생성하며 기존 `.env`는 덮어쓰지 않는다. `.env`와 `.local-data`를 Git·Drive에 업로드하지 않는다.

```powershell
./scripts/Initialize-Environment.ps1
docker compose --env-file .env -f infra/compose.yml up -d --build --wait --wait-timeout 240
python scripts/verify-environment.py
```

Frontend는 `http://127.0.0.1:5173`, Spring API는 `http://127.0.0.1:18080`이다. 이 호스트의 8080 포트 바인딩이 Windows에서 거절되어 API 호스트 포트만 18080으로 변경했다. 컨테이너 내부 Spring 포트는 8080을 유지한다. FastAPI·PostgreSQL·Redis·Neo4j는 호스트 포트를 게시하지 않는다. frontend의 `/api`는 Spring으로만 프록시한다. 2단계에서는 회원가입·로그인·프로필·탈퇴·담당 관계 화면을 제공하며 일반 채팅·AI 상담은 후속 단계다.

중지는 아래 명령을 사용한다. 볼륨과 DB 데이터를 제거하는 옵션은 포함하지 않는다.

```powershell
docker compose --env-file .env -f infra/compose.yml down
```

개별 개발 검증:

```powershell
npm --prefix frontend ci
npm --prefix frontend run build
./backend/gradlew.bat --no-daemon -p backend build
python -m venv ai-service/.venv
./ai-service/.venv/Scripts/python.exe -m pip install --require-hashes -r ai-service/requirements-dev.lock
Push-Location ai-service
./.venv/Scripts/python.exe -m pytest -q
Pop-Location
```

1단계에는 Java 테스트가 없었고 2단계부터 비밀번호·JWT JUnit 테스트를 실행한다. 실제 DB 초기화·기동·재기동은 환경 통합 검증에서, 회원·인증과 Redis 장애는 아래 인증 검증에서 확인한다.

## 회원·인증 실행 및 검증

기존 환경에도 `Initialize-Environment.ps1`를 다시 실행하면 기존 값을 보존하면서 누락된 AUTH_JWT_KEY/AUTH_REFRESH_HMAC_KEY만 생성한다. 재실행으로 비밀정보를 교체하지 않는다. 실제 `.env`의 비밀정보는 공유하지 않는다.

```powershell
python scripts/verify-auth.py
```

이 검증은 가상 회원과 초대만 만들고 종료 시 해당 UUID fixture만 정리한다. 인증 Redis를 잠시 정지해 장애 거절을 검증한 뒤 finally에서 복구하므로 개발 중인 다른 요청이 없는 시점에 실행한다. FLUSHDB·볼륨 삭제는 사용하지 않는다.

학생은 화면에서 직접 가입할 수 있다. 선생님은 운영자가 신원/권한을 외부 확인한 뒤 아래 명령으로 email 귀속 단회 가입 코드를 발급한다. 출력 코드는 비공개로 전달하고 로그·Git·Jira·Drive에 남기지 않는다. 유효기간은24시간이다.

```powershell
python scripts/create-teacher-invitation.py --email teacher@example.test --verified-by verification-reference
```

선생님은 가입 시 해당 코드를 입력한다. 가입 후 학생이 알려준 회원 UUID로 담당 관계 초대를 보내고 학생이 로그인해 수락한다. 양측이 연결을 해제할 수 있다. 비밀번호는12자 이상·UTF-8 72바이트 이하로 입력한다. 회원 탈퇴는 현재 비밀번호 재확인을 요구한다.

개발 cookie는 HTTP loopback에서만 Secure=false다. 배포 시 TLS와 AUTH_SECURE_COOKIE=true, 실제 Origin allowlist를 명시하고 로컬 Compose 설정을 운영에 그대로 사용하지 않는다. JWT 키 교체는 새 AUTH_JWT_KEY/KID와 이전 AUTH_JWT_PREVIOUS_KEY/KID를 동시에 주입한 뒤 최대 Access15분 경과 후 이전 키를 제거하는 절차다. 운영 개인정보·보관·부하/전체 보안 검증은12단계까지 완료해야 한다.

## 확정한 의존성과 경계

| 영역 | 잠금/검증 |
| --- | --- |
| frontend | React19.3.1, TypeScript6.0.3 JS compiler, Vite8.4.0, @stomp/stompjs7.5.0, npm package-lock.json |
| backend | Java21, Boot4.0.10 BOM, Gradle8.14.3 Wrapper SHA256, gradle.lockfile 및 dependency verification SHA256 |
| AI API | Python3.12, FastAPI0.162.7, Uvicorn0.54.0, SQLAlchemy2.1.9, psycopg3.3.9, Pydantic2.14.4, requirements.lock의 해시 |
| AI 테스트 | pytest9.2.0, Starlette가 요구하는 httpx2로 맞춰 기존 httpx 폐기 경고 해소. requirements-dev.lock 별도 |
| 컨테이너 | infra/images.lock.json과 Dockerfile/Compose의 digest 고정 |
| CI | .github/workflows/environment.yml의 공식 Actions commit SHA 고정 |

Neo4j는 초기 후보 2026 계열 대신 이번 환경에서는 지원되는 5.26 LTS community 이미지를 선택하고 digest로 고정했다. 실제 GraphRAG 및 driver 연결은 10단계 범위다. LangChain/LangGraph/Checkpointer 의존성은 4~6단계에서 추가하며 현재 Agent가 구현된 것으로 보고하지 않는다.

PostgreSQL의 로컬 부트스트랩/migration 계정은 확장 설치를 위한 관리자다. Spring 일반 연결은 비관리자 `tutor_app`, Python 연결은 비관리자 `tutor_ai`를 사용한다. Flyway만 schema DDL을 수행하며 worker는 memory/rag schema에만 접근한다. 운영 배포에서는 migration을 별도 job/계정 경로로 분리한 뒤 실제 학생 데이터를 사용한다.

실제 로컬 검증은 모두 통과했다: Docker hello-world, frontend typecheck/build, backend Windows/Linux 이미지 빌드, Python 테스트 2개(경고 없음), 7개 healthy 서비스, 비공개 포트, API, pgvector·Flyway·DB 역할, checkpoint Redis JSON/Query Engine, Neo4j 인증 및 Spring 재기동 후 migration 중복 방지. 원격 CI·최종 develop 병합 이력은 TUT-2와 해당 PR에서 확인한다.

Redis의 배포 이미지에 모듈 파일이 포함되어 있어도 기본 `redis-server` 명령만으로 JSON/검색이 활성화되지는 않았다. `infra/redis/start.sh`에서 checkpoint 인스턴스에 필요한 rejson·redisearch만 명시적으로 로드하고 실제 JSON.SET/GET과 FT._LIST를 검증했다. 인증·큐 Redis는 core 인스턴스로 분리한다.

해결한 호환 문제: Vite CSS 타입 선언 추가, Linux에서 추가로 읽는 JUnit BOM module 4개의 공식 Maven Central/Plugin Portal 해시 대조·등록, Starlette의 httpx2 테스트 의존성 정합성, Neo4j 환경변수의 설정 오인 제거, Windows 8080 바인딩 제한에 따른 호스트 API 포트 변경. 각 변경 이후 해당 빌드·테스트 또는 전체 통합 검증을 다시 통과했다.

통합 검증 스크립트는 실제 컨테이너의 healthy 상태·비공개 포트·API·pgvector·Flyway·DB 역할·Redis JSON/Query Engine·Neo4j 인증 및 Spring 재기동 후 migration 중복 방지를 확인한다.

설치 기준: [Docker Desktop Windows 공식 설치 문서](https://docs.docker.com/desktop/setup/install/windows-install/).

## 일반 채팅 실행 및 검증

3단계는 단일 Spring replica 기준이다. Compose 재빌드 시 Flyway V3가 방·메시지·읽음·Outbox·알림 테이블을 추가한다. 기존 V1/V2를 수정하거나 볼륨을 초기화하지 않는다. frontend는 `/ws`를 Spring으로 upgrade proxy한다.

학생/선생님이 로그인한 뒤 `내 정보·담당 관계`에서 초대·수락을 완료한다. 일반 채팅의 `연결된 선생님/학생과 대화 시작`으로 방을 만들고 두 브라우저 프로필에서 메시지를 주고받는다. 저장 확정·읽음, 답변 연결, 이전 대화, 알림, 실패 메시지의 같은 키 재시도를 제공한다. 새로고침·재접속은 DB 이력으로 복구한다. AI 상담은 아직 제공하지 않는다.

```powershell
python scripts/verify-chat.py
```

이 검증은 실제 RFC6455/STOMP 클라이언트와 가상 계정만 사용한다. 가상 방에 한정된 임시 DB trigger, 해당 개발 Redis의 XADD/XACK ACL 변경 및 backend 재시작으로 장애를 재현하고 finally에서 원복한다. 다른 테스트·개발 요청과 동시에 실행하지 않는다. 테스트 소유 UUID만 정리하며 FLUSHDB·전체 메시지 삭제·볼륨 제거는 사용하지 않는다. API별 계약은 [CHAT_IMPLEMENTATION](CHAT_IMPLEMENTATION.md)을 따른다.

API 목록은 cursor로 페이지 처리한다. 현재 최소 화면의 방·담당 관계·알림 목록은 각각 첫100건이며 메시지는 이전 대화 및 after cursor 복구를 제공한다. 대규모 목록 UI·전체 접근성/E2E 자동화는11단계, 운영 부하·백업·보관 검증은12단계에서 확장한다.

## AI 기본 상담 실행 및 검증

`Initialize-Environment.ps1`는 기존 값을 보존하며 누락된 `AI_SERVICE_JWT_KEY`를 생성한다. Compose 재빌드 후 Flyway V4가 별도 AI schema의 세션·turn·원본·Outbox 테이블을 추가한다. 설치된 Ollama는 localhost:11434를 유지하고 ai-service가 host.docker.internal로 연결한다. `OLLAMA_URL`은 신뢰할 수 있는 서버 설정이며 학생 입력으로 바꾸지 않는다. 모델은 gemma4:e2b와 AI_BASIC_DESIGN의 digest를 일치시킨다. 모델이 없어도 DB health는 유지되며 상담 요청은503으로 거절한다.

학생 로그인 후 `AI 학습 상담 → 새 상담 시작`에서 질문한다. 선생님에게는 이 화면과 API를 허용하지 않는다. 요청 중 상태, 실패 시 같은 키 재시도, 이력 새로고침/페이지, 상담 종료를 제공한다. 4단계는 동기 turns 개발 검증용이며 최대95초의 내부 응답을 기다린다. 큐·취소·스트리밍·기억/RAG는 아직 없다.

```powershell
python scripts/verify-ai.py
python scripts/verify-ai.py --live
```

기본 검증은 ai-service만 임시 환경변수로 재생성해 컨테이너 loopback의 결정적 가상 Ollama를 사용하고 finally에서 실제 설정으로 복원한다. 실제 DB에서 원자 저장 장애·동시 요청·lease/fence·모델 오류/timeout·탈퇴 경합과 가상 계정 정리를 수행한다. 다른 테스트/사용자 요청과 동시에 실행하지 않는다. `--live`는 실제 설치 모델의 한국어 수학 질의·digest·실제 context_length·적재 크기·지연을 별도로 측정하며 가상 결과로 대체하지 않는다. 임시 측정 파일은 ignored outputs/ai-verification에만 저장한다.

Python 의존성은 LangChain1.5.2/core1.8.5, LangGraph1.2.24, langchain-ollama1.2.0, Ollama client0.6.3, PyJWT2.15.1과 공통3.12 조합으로 resolve했다. prod/dev 해시 lock을 사용한다. langgraph-checkpoint가 전이 의존성으로 설치되어도4단계에는 Saver를 연결하지 않는다. checkpoint Redis·장기 기억·검색을 구현한 것으로 해석하지 않는다.

## AI 비동기 응답 실행 및 검증

5단계부터 `Initialize-Environment.ps1`가 기존 값을 보존하고 누락된 AI_WORKER_JWT_KEY를 생성한다. Compose 전체 재빌드로8개 서비스와 Flyway V5를 적용한다. `ai-worker`는 같은 Python 소스로 별도 실행되며 DB 비밀번호 없이 Redis/worker JWT/신뢰된 모델 경로만 받는다. health는 worker 이벤트 루프 liveness 파일 기준이며 모델 준비·작업 backlog와 구분한다. 모델이 없어도 질문은202로 등록하고 한도 내 재시도 후 FAILED/DLQ로 수렴한다.

```powershell
python scripts/verify-ai-async.py
python scripts/verify-ai-async.py --live
```

기존 `verify-ai.py`는 위 비동기 검증의 호환 명령이다. 동기 `/turns`는410으로 종료한다. 새 질문은 `/messages`202, 상태/취소는 `/ai/jobs/{id}`, 종료/삭제는 해당 session API다. 학생 화면에서 작업 상태·임시 미리보기·응답 취소·삭제 확인을 제공한다. 종료는 신규 입력만 막고 기존 작업을 저장하며 삭제는 진행 중 결과를 거절한다. 새로고침/재접속은 DB 이력·job 상태로 복구한다.

기본 검증은 이 프로젝트 worker를 일시 정지/재생성하고 private ai-service 컨테이너에만 스트리밍 가상 Ollama를 실행한다. worker SIGKILL, 대상 UUID lease/시각 조정, 이 Redis의 일시 XADD/XACK ACL 거절, 소유 stream entry 제거/idle 이동 및 임시 DB trigger로 경합·장애를 재현한다. 다른 사용자 요청/테스트와 함께 실행하지 않는다. finally에서 ACL·worker 모델 설정을 복구하고 소유 UUID·trigger·가상 계정만 정리한다. Redis FLUSH/전체 stream 제거·볼륨 초기화는 하지 않는다. 테스트 성공 전 중단한 경우 임시 outputs/ai-async-verification/compose.stub.yml 여부와 worker/AI 서비스 상태를 확인하고 실제 Compose 설정으로 복구한다.

내부 worker 인증의 metrics는 상태·pending Outbox/cleanup·stale lease·DLQ를 제공한다. DLQ는 자동 재실행하지 않는다. 정상 전송도 at-least-once이며 final은 DB Outbox와 원본 조회가 기준이다. 원본 삭제 후 UUID/tombstone/terminal 메타데이터는 부활 방지용으로 유지한다. 운영 보관·백업 만료는 별도 정책이 필요하다. Redis client7.4.1을 prod/dev 해시 lock에 추가했고 모델/Agent 고정 버전은 유지한다.

## 6단계 단기 기억

Compose 전체 재빌드로 V6/V7·AsyncRedisSaver0.6.0과 SQLAlchemy asyncio 의존성을 적용한다. 기존 모델/Agent 버전은 유지한다. checkpoint 자격은 backend와 내부 ai-service에만 전달한다. Redis index revision1은 app/checkpoint_schema_v1.py가 공식 Saver의 JSON schemas를 비파괴 setup하고 tutor:checkpoint:schema 버전을 검사한다. 다른 버전은 자동 덮어쓰지 않고 준비 실패로 처리한다. 원본과 별개인 ai_checkpoint_cleanup ledger가 Redis 삭제 완료를 기록한다.

```powershell
python scripts/verify-memory.py
```

다른 요청/장애 테스트와 동시에 실행하지 않는다. 검증은 worker/AI 서비스 재시작, checkpoint Redis 일시 중지, 소유 UUID의 완료/만료 시각 이동으로24시간 정책을 재현한다. 마지막에는 기존 서비스·가상 계정/소유 key를 복구·정리한다. FLUSH/볼륨 제거를 하지 않는다.

Redis 백업 복원은 writer(ai-worker/ai-service)를 중지한 상태에서 수행한다. DB 복원/삭제 ledger를 먼저 확인하고 ai-service의 DB 기반 sweep으로 취소·삭제·만료·비승인 namespace를 정리한 후 worker를 재개한다. 운영 백업/재해 복구 전체 검증은12단계다. 정상 Redis 재시작은 DB guard가 stale 실행을 차단한다. enqueue가 checkpoint Redis 장애로503이면 복구 후 같은 clientMessageId로 재시도한다. 읽기·UI 새로고침은 수명을 늘리지 않는다.

## 7단계 Context Engineering

전체 Compose 재빌드로 V8과 새 Python context 모듈을 적용한다. 모델/의존성 lock은 변경하지 않는다. 고정 gemma4:e2b digest/실제 num_ctx4096·생성256·thinking=false를 사용하고 모델 info.context_length를 확인한다. 입력 budget2560은 출력 reserve1024·여유512를 제외한 값이며 UTF-8/framing 보수 추정이다. 정확한 tokenizer 수치와 구분한다. Ollama 실제 prompt/eval count를 검사하고 truncate=false/shift=false를 명시한다.

```powershell
python scripts/verify-context.py
python scripts/verify-ai.py --live
```

컨텍스트 검증은 소유 UUID의 결과/Outbox rollback trigger·동시 reset·긴 인용 요약 실패·private Ollama의 사용량 초과를 재현한다. worker/ai-service를 임시 설정으로 재생성하므로 다른 요청/장애 테스트와 동시에 실행하지 않는다. finally에서 worker 모델·서비스·소유 계정/key/trigger만 복구·정리한다.

최신 수치만 있는 worker `/tmp/tutor-context-metrics.json`은 임시 운영 측정이며 restart 후 유지하지 않는다. --live는 실제 prompt/output/estimate·지연·정답을 ignored outputs/context-verification에 저장한다. 압축 추출 예약은 RESERVED 상태로만 남으며8단계 실제 추출 worker는 아직 없다. 학생 context DELETE는 원본을 보존하고 단기 문맥을 무효화한다. UI 통합은11단계다.
