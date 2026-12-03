# 일반 채팅 지연 분석·개선

2026-12-03, TUT-98/TUT-102, Java21, 개발·검증용 가상 데이터.12단계 전체 완료/운영 SLA 판정과 구분한다.

## 기준 측정과 원인

동일 로컬9서비스에서 가상50명/25방/50WS,250 POST·250 GET·500수신을 측정했다. 수신자는 전송과 동시에 읽고2초 client heartbeat를 보낸다. 송신 시작 시각과 수신 시각은 같은 Python 프로세스의 monotonic clock을 사용한다. HTTP CSRF는 부하 시작 전에 취득한다. fixture 생성/정리는 측정 구간 밖이다. 모든 원본/알림/Outbox·Redis family는 생성한 소유 UUID만 정리한다.

현재 Windows Python3.12.6의 monotonic 구현은 GetTickCount64, 해상도15.625ms다. 표의 ms 값은 이 해상도의 로컬 표본이며 소수점 자릿수가 실제 정밀도를 의미하지 않는다. 같은 clock/부하 조건으로 비교하고 모델 호출·운영 네트워크/브라우저 렌더/재접속은 측정하지 않는다.

추가 기준 시험 `baseline-stages`에서 송신→수신 p95=30188ms, REST 쓰기1250ms/읽기718ms,250개 메시지 누락·영구 중복0이었다. Outbox 생성→게시 정산 p95=29271.1544ms, 게시 정산→소비 트랜잭션 시작728.11695ms로, 대부분의 지연이 게시 이전에 있었다. JVM stack에서도 게시자의 OutboxRepository.sent JDBC update가 PostgreSQL 응답을 기다리는 경로를 확인했다. 단일 메시지별 claim/정산 트랜잭션을 반복하고20건 후500ms 쉬는 경로를 개선 대상으로 정했다. 디스크 fsync만을 별도 계측해 원인으로 확정한 것은 아니다.

Outbox created_at은 원본 트랜잭션 시작에 가깝고 published_at은 XADD 후 DB 정산 시각이며 processed_at은 소비 트랜잭션 시작 시각이다. 실제 DB 커밋→브라우저 렌더 지연과 같지 않다. 소비가 게시 정산을 앞서면 published_at이 비어 있거나 소비 시작과의 차이가 음수가 될 수 있어 표본 수를 함께 기록하고 생성→소비 시작을 별도로 집계한다. 주 비교 수치는500개 실제 WS 송신→수신이다.

## 변경과 안전 조건

OutboxPump/Repository는 최대50건을 한 트랜잭션으로 claim하고, XADD 성공/미전송을 lease 조건으로 한 트랜잭션에서 정산한다. 소비도 최대50건의 processed/DELIVERED를 묶어 커밋한 뒤 Redis ACK를 보낸다. 게시 정산/소비는 UUID 오름차순으로 행을 잠그고 전달은 원래 Stream 순서를 따른다.50ms polling·bounded batch이며 Java21·서비스 수·DDL은 유지한다.

원본 메시지 커밋 전에는 게시하지 않는다. 부분 XADD/정산 DB 장애·소비 중간 실패·미ACK 재시작의 재처리를 유지한다. 새 lease/DELIVERED를 이전 게시자가 덮어쓰지 않으며 bookkeeping rollback 후 보인 프레임은 재전달될 수 있다. exactly-once 전달을 주장하지 않는다. AuthVerifier는 매 전송의 사용자 상태/version을 scalar query로 새로 읽어 batch JPA entity cache를 피한다. Redis family/JWT 시각·방/관계 ACL·WS 회수 검사는 유지한다.

묶음 처리/기존 pool5 시험에서 WS p95=2859ms로 기준보다90.5% 줄었고 REST 쓰기1453ms/읽기968ms였다. 별도 임시 pool10 비교에서 WS2469ms·쓰기1312ms·읽기578ms, 누락/영구 중복0을 확인했다. 기존 stack에는 Hikari 대기32개가 관찰됐고 pool10 snapshot에는0개였다(같은 작업의 전체 대기시간을 증명하는 수치는 아님). Docker27회 관찰 표본에서 backend 메모리 최대63.57%/768MiB, PG19.87%/512MiB였으며 CPU 최대backend306.53%/PG51.52%였다. setup/측정/정리를 포함한 주기 표본의 최대 관찰값이며 순간 최대를 보장하지 않는다. 비교 후 임시 설정을 복구한 다음 Hikari 상한10을 정식 설정에 반영했다.

SocketRegistry.require()가 매 메시지의 JWT 시각/계정/version/family를 확인한 뒤 같은 interceptor 안에서는 현재 방 ACL만 추가 조회하도록 중복 인증 호출을 제거했다. 권한 캐시는 도입하지 않았다. 이 최종 조합은 추가 회귀·50명 측정으로 검증한다. 후보500ms를 통과했다고 보고하지 않는다.

## 최종 로컬 비교

| 설정 | REST 쓰기 p95(ms) | REST 읽기 p95(ms) | 송신→WS 수신 p95(ms) | 측정 구간(s) |
| --- | ---: | ---: | ---: | ---: |
| 기존 코드/pool5 | 1250 | 718 | 30188 | 35.922 |
| 묶음 Outbox/pool5 | 1453 | 968 | 2859 | 6.828 |
| 묶음 Outbox/pool10 임시 비교 | 1312 | 578 | 2469 | 5.875 |
| 최종 pool10/중복 인증 조회 제거 | 1422 | 437 | 2031 | 4.109 |

각 행은50명/250 POST·250 GET·500수신의 한 차례 표본이며 전부 누락/영구 중복/관찰한 전달 중복0이었다. 최종 수신 p95는 같은 날 기준 대비93.3% 감소했다. 최종 p50은 쓰기234ms/읽기203ms/수신1204ms다. 읽기 p95는 이 표본의 후보500ms 이내였지만 **쓰기 p95는 기존보다 높고, 쓰기/수신 목표500ms는 충족하지 못했다.** 전체 REST 개선/운영 SLA 달성을 주장하지 않는다. 추가 SQL 왕복·쓰기 꼬리 지연 분석과 반복/지속 부하 검증이 남아 있다.

최종 Outbox 생성→소비 시작 p95=1118.7441ms(250건), 생성→게시 정산861.5926ms(205건), 게시 정산→소비 시작465.9846ms(205건)이었다. 소비가 먼저 완료한45건은 published_at 표본에서 빠지므로 게시 수치를250건 전체 지연으로 해석하지 않는다.

## 검증 기록

Java21 build/JUnit17(새 부분 XADD/정산 실패2건 포함)을 통과했다. 실제 PG/Redis/STOMP 일반 채팅 회귀에서 소비 bookkeeping 강제 실패→pending 보존→2건 재처리·알림/원본 중복 없음, 원본 rollback·XADD 장애·멱등/충돌·재게시/미ACK 재시작·구독/토큰/관계 회수·cursor/읽음/오프라인·로그/AI 분리를 통과했다. 변경 후 같은50명 부하·인증/UI 회귀와 최종 CI/PR 검증은 실행 결과를 추가한다.

최종 코드로 verify-auth.py(동시 refresh/replay·탈퇴/version/family·Redis 중단 fail-closed/복구·로그), verify-chat.py(새 batch rollback 포함), verify-ui.py(API/PG 범위·E2E4 PASS,1.2분)를 순차 통과했다. 이후 최종50명 부하/소유 fixture·family 정리를 통과했다. 필수 Linux CI와 PR/develop 병합은 별도 확인 전까지 미완료다. 취약점 조치·AI queue/모델 자원·백업 복원 등12단계 나머지 작업은 계속 진행 중이다.

공유 보고에는 집계만 기록하고 raw trace·가상 자격정보를 넣지 않는다. 실제 측정 JSON/log/stack은 ignored outputs/performance에만 보관한다.
