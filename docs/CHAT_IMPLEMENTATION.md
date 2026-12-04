# 3단계 일반 채팅 구현 계약

TUT-6/TUT-37~46, WBS03.01~03.10. 단일 Spring replica와 PostgreSQL을 원본으로 사용한다. 일반 채팅 데이터는 AI 세션·기억·RAG에 전달하지 않는다.

## 저장과 권한

활성 관계 하나당 방 하나를 UNIQUE(relation_id)로 보장한다. 관계 해제 후 다시 연결되면 새로운 관계·방을 사용하며 이전 방은 접근할 수 없다. 변경 시 참여 사용자 UUID 오름차순→관계→방 순서로 잠근다. 탈퇴/관계 해제와 같은 사용자 잠금을 공유한다. 메시지 sender는 인증 주체로만 정한다. body는 CRLF를 LF로 바꾸고 가장자리 공백을 제거하며 UTF-8 8,000바이트/비공백/허용 제어문자를 검증한다.

방 잠금 아래 순번 할당·원본 메시지·Outbox 이벤트·수신자 알림을 한 트랜잭션에 기록한다. 이벤트 하나를 인가된 양측의 user queue로 전달한다. 동일 room/sender/clientMessageId와 canonical request hash는 기존 결과, 다른 내용은409다. replyTo는 동일 방 복합 FK와 서비스 검사로 검증한다. 알림은 온라인 여부와 무관하게 원본을 남겨 오프라인 누락을 방지한다.

## Outbox와 Redis Streams

12단계 지연 개선은 최대50건을 한 claim 트랜잭션으로 확보하고 XADD 성공/미전송을 같은 lease 조건으로 묶어 정산한다. 일부 XADD 실패 시 미전송만2초 후 재시도하며, 정산 DB 장애 시30초 lease 만료로 복구한다. 이미 DELIVERED인 행이나 새 lease를 이전 게시자가 덮어쓸 수 없다. 소비는 최대50개 이벤트를 UUID 오름차순으로 잠그고 원래 Stream 순서로 전달·processed/DELIVERED를 한 트랜잭션으로 확정한 뒤 ACK한다. 중간 실패는 bookkeeping 전체를 rollback하고 이미 보인 프레임은 재전달될 수 있다. 수신자는 eventId/messageId로 중복 제거한다. 게시 정산과 소비가 같은 행 잠금 순서를 사용한다. idle poll은50ms이며 단일 replica·고정 consumer·원본 커밋 후 전달 원칙은 유지한다.

묶음 소비 중에도 인가는 매 전송마다 확인한다. 사용자 상태/인증 version은 JPA entity 재사용 대신 fresh scalar query로 읽어 같은 batch의 1차 캐시가 계정 회수를 가리지 않도록 한다. Redis family·JWT 시각·현재 관계/방 ACL과 기존 WS 회수 이벤트 검사는 유지한다. DB 스키마·인덱스/보관 정책 변경은 없다.

WebSocket interceptor는 SocketRegistry.require()의 현재 계정/version·family·JWT 시각 확인 뒤 별도의 현재 방 ACL query를 수행한다. 같은 interceptor 안에서 인증 전체를 두 번 반복하지 않으며, 변경 유스케이스의 잠금 아래 검증은 그대로 둔다. 로컬50명 비교에서 관찰한 DB 연결 대기를 줄이기 위해 Hikari 상한을5→10으로 조정한다. 다른 환경의 최대 연결 수/메모리 예산은 별도 산정하며 무제한 pool이나 인증 캐시는 사용하지 않는다.

일반 채팅 전용 `tutor:chat:events`, `chat-v1` group, 단일 replica 고정 consumer를 사용한다. 이벤트에는 eventId만 넣고 본문·JWT는 넣지 않는다. DB lease/SKIP LOCKED로 claim하고 XADD 후 SENT로 갱신한다. consumer는 원본과 현재 권한을 조회해 전달하고 DELIVERED/processed_events를 기록한 뒤 ACK한다. 자체 pending부터 복구한다. 게시 후 장애는 재게시될 수 있으며 eventId/notification UNIQUE로 수렴한다. SENT 미완료60초/만료 lease는 DB에서 재게시해 stream 유실도 복구한다. delivered 원본은 후속 운영 보관 정책에 따라 정리한다.

현재 고정 consumer는 단일 Spring replica 전용이다. 다중 replica 운영 전 broker/user destination fanout과 consumer 소유권을 재설계한다. 전달은 at-least-once이며 WS 전송 자체를 영구 수신 보장으로 간주하지 않는다. 재접속의 기준은 DB cursor다.

## 조회와 읽음

방 목록·알림은 cursor 페이지를 사용한다. 메시지 cursor는 roomId/seq를 HMAC 서명한 불투명 값이다. before와 after를 동시에 받을 수 없고 타 방/변조 cursor는400이다. 기본30/최대100개다. 과거 조회는 최신 구간을 오름차순으로 반환하고 after는 누락 복구용 오름차순이다. 읽음은 실제 방 순번 상한 이하이며 GREATEST로 단조 증가한다. unread는 마지막 읽음 이후 상대 메시지만 센다. 상대 읽음 위치도 반환한다.

## WebSocket

`/ws`, STOMP1.2. HTTP handshake Origin을 제한하고 query token을 거절한다. CONNECT Authorization header JWT를 인증한 뒤 원문 header를 제거한다. SEND는 `/app/chat/rooms/{id}/messages`, `/read`만, SUBSCRIBE는 본인 `/user/queue/events`, `/errors`만 허용한다. native user/sender header로 Principal을 정하지 않는다. 매 SEND/SUBSCRIBE와 outbound 전달에서 JWT 유효 시각·Redis family·DB 상태와 방 권한을 다시 확인한다.

관계 해제·탈퇴 after-commit 이벤트는 당사자의 WS를 닫는다. family 폐기/replay 이벤트도 해당 연결을 닫고1초 주기 재검사로 만료/의존 장애를 차단한다. 최초 CONNECT10초, 사용자당5연결, 프레임16KB, 송신 버퍼128KB/10초 제한을 둔다. heartbeat는10초 협상, presence TTL60초/갱신20초 기준이다. 잘못된 프로토콜은 비밀정보 없는 ERROR/close로 처리한다.

## 접속 상태와 화면

Redis 사용자별 연결 ZSET의 만료 시각으로 다중 연결을 집계한다. 하나라도 활성일 때 온라인이며 REST 조회는 담당 범위·최대50명이다. disconnect는 해당 연결만 제거한다. AI 작업 상태와 연동하지 않는다. 화면은 메시지 전송 중/확정/실패와 동일 키 재시도·답변 연결·이전 대화/읽음·알림을 제공한다. reconnect는 새 JWT CONNECT 후 DB 이력을 동기화한다.

## 검증 게이트

응답은 MessageView/NotificationView DTO로 분리하며 영속 계층 객체를 직접 외부에 노출하지 않는다. 구독 receipt는 실제 UserDestination 처리가 끝난 뒤 발급한다. 인증 GET에서 CSRF 쿠키를 교체하는 세션 인증 전략은 stateless JWT 경로에서 사용하지 않으며 CSRF/Origin 검증은 유지한다. 인증 갱신 실패는 화면에서 재시도하고 재연결 후 서명된 after cursor로 DB 누락을 복구한다.

실제 PG/Redis/WS client로 중복 경합/충돌·rollback 무전달·XADD 장애·재게시/pending 복구·범위/구독/토큰/관계 회수·읽음 단조·cursor/오프라인·다중 접속/TTL·알림 멱등과 AI 데이터 경계를 검증한다. 기존 인증·환경 회귀도 실행한다. 모든 검증과 필수 CI 및 develop PR 병합 후 완료 처리한다.
