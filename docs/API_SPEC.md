# API 계약 초안

## 11단계 개인 학습 집계

학생 전용 GET `/api/v1/learning/overview`. query parameter/studentId를 받지 않는다(400), 교사403/미인증401. 응답: generatedAt(ISO)/timezone=Asia/Seoul, sessions(total/open/closed), jobs(status/count), activity(date/questions/completed, 최근7일), memories(type/status/count, 현재 유효 ACTIVE/CONFLICT), documents(owned/status/count, 본인/유효 공유), observations(기존 본인 유효 관찰), observationsPending(본인 투영 갱신 대기), catalog(기존 자체 작성 개념/관계). 삭제/삭제 중 상담의 작업은 제외한다. 활동은 등록 날짜별 질문 중 현재 완료된 건수이며 성적/능력/학습효과를 추론하지 않는다. 본문·질문·일반 채팅·이메일은 집계하지 않는다. 단순 조회이며 새 파생 기억/DDL은 없다. [통합 UI 계약](INTEGRATED_UI_IMPLEMENTATION.md)을 따른다.

## 10단계 GraphRAG 추가 계약

모든 공개 경로는 `/api/v1`이며 학생 인증 주체를 사용한다.

| 메서드·경로 | 요청/응답 |
| --- | --- |
| GET /learning/graph/catalog | 자체 작성 catalog version, concepts(id/label/aliases), prerequisites(before/after), source |
| GET /learning/graph/observations | 본인의 유효한 items(id/memoryId/conceptId/label/kind=SELF_REPORTED_DIFFICULTY/confidence/expiresAt/sourceRevision) |
| POST /learning/search | query, strategy=HYBRID(기본) 또는 VECTOR; 기존 items에 retrieval 추가, mode/graphReason/learningPath/graphAddedChunks/profile |

learningPath는 최대5개(id/label/depth 0~2/selfReportedDifficulty/confidence)다. mode는 HYBRID_GRAPH_VECTOR 또는 VECTOR_ONLY. fallback 사유는 VECTOR_REQUESTED/NO_SEED/PROJECTION_PENDING/GRAPH_NOT_READY/GRAPH_UNAVAILABLE/PROJECTION_CHANGED/PROJECTION_MISMATCH/INVALID_GRAPH_SOURCE/NO_GRAPH_MATCH다. 별도 client studentId/Cypher/필터를 허용하지 않는다. 학생 범위 실패는 fallback으로 우회하지 않는다.

내부 FastAPI POST `/internal/v1/ai/graph/{schema,status,project,lookup,audit}`는 tutor:graph HMAC JWT/bodyHash/30초만 허용한다. schema는 version1 명시 운영, project는 kind/entity/version/token/active와 제한된 metadata만 받는다. lookup은 서버 검증 studentId/seeds<=3/documentIds<=200/observationIds<=50/now만 받는다. 외부 공개하지 않는다.

## 9단계 자료·검색 구현 계약

학생 전용 `/api/v1/learning` 진입점이며 본인/명시적 공유 권한을 검증한다. 교사403, 타 학생 자료/구 revision 원문404, revision 충돌409, 지원하지 않는 업로드400/413, 파서 실패는 문서 FAILED/INVALID_DOCUMENT로 조회한다. 모든 변경은 CSRF/Origin 검증 대상이다.

| API | 요청/응답 |
| --- | --- |
| POST /documents | clientDocumentId/filename/mediaType/contentBase64 →202 문서 metadata. 전체 요청180,000바이트·원본128KiB·TXT/PDF |
| GET /documents | cursor/limit(기본30) →PageResult, 본인/유효 공유 metadata·owned·owner에게만 grants |
| POST /documents/{id}/replace | revision/filename/mediaType/contentBase64 →202 새 revision·이전 자료 즉시 차단 |
| POST /documents/{id}/reindex | revision →202 새 revision·동일 고정 프로필 재인덱싱 |
| DELETE /documents/{id} | revision →DELETED, 본문/벡터 제거 및 tombstone 유지 |
| POST /documents/{id}/grants | studentId →문서 metadata, 소유자의 명시 공유 부여 |
| DELETE /documents/{id}/grants/{student} | 공유 회수·영향 학생 epoch/head/실행 무효화 |
| GET /documents/{id}/chunks/{ordinal}?revision=N | 현재 READY revision·권한 재검증한 원문 청크 |
| POST /search | query(최대1,600 UTF-8바이트), 학생 필터 지정 불가 →items/EXACT_COSINE/profile, ACL→중복 본문 제거→top5 |
| GET /answers/{job}/sources | 본인 성공 AI 작업의 현재 유효한 참고 출처·label·documentId/revision/page/ordinal/body |

FastAPI 내부 `/internal/v1/ai/rag/parse`(mediaType/contentBase64)와 `/rag/embed`(texts1~4개, 각1,600 UTF-8바이트 이하)는 tutor:rag scope JWT/bodyHash/30초를 검증한다. parse는 격리 subprocess, embed는 고정 digest/비절단·1024차원을 검증한다. FastAPI의 rag 테이블 SELECT는 허용하지 않는다. Spring load는 `rag:[{id,documentId,revision,ordinal,page,title,body}]`를 Context 예산에 포함하고 실제 노출한 출처만 presented로 기록한다. worker의 load 대기는 임베딩을 포함해70초이며 heartbeat/DB deadline은 유지한다.

## 8단계 기억 API 구현 계약

과거 단계/목표 초안보다 이 절과 [LONG_MEMORY_DESIGN](LONG_MEMORY_DESIGN.md)이 우선한다. GET `/api/v1/ai/memories?cursor=&limit=30`은 본인 ACTIVE/CONFLICT·미만료·유효 출처 기억을 PageResult로 반환한다. 각 항목은 id/type/value/status/revision/manual/confidence/expiresAt/updatedAt/sources(sessionId/jobId/messageId/createdAt)다. PATCH `/api/v1/ai/memories/{id}`는 `{revision,value}`, DELETE는 `{revision}`이다. 값360 UTF-8바이트 이하의 학습 진술, revision 충돌409·타 학생404·교사403·CSRF/Origin 검증을 적용한다. 수정은 수정된 기억, 삭제는 `{status:"DELETED"}`를 반환한다.

전용 memory-worker는 POST `/internal/v1/memory/claim`에 `{workerId}`를 보내200 `{id,attempt,fence,epoch,sources:[{sourceId,body}]}` 또는204를 받는다. `/jobs/{id}/stage`는 위 Execution+`candidates:[{sourceId,type,value}]`를 받아204, `/complete`는 Execution으로 원자 게시하고 상태를 반환한다. 완료 요청 중복은 재게시하지 않는다. 이미 완료된 동일 실행 요청은 과거 epoch라도 상태만 반환하며 게시 권한을 복원하지 않는다. 응답 유실은 같은 fence로 재전송한다. 다른 epoch/lease/fence/세대·삭제는409, DB 장애는503이다. 과거 초안 `/internal/v1/ai/memories/commit`은 구현 경로가 아니다.

Spring→FastAPI memory/load|save에 서버 결정 `memoryEpoch`와 최대3개 MemoryQuote(id/type/value/revision)를 포함한다. load는 history/summary/선택 memories/estimatedTokens/estimator를 반환한다. 외부 클라이언트는 student/thread/epoch/검색 필터를 지정할 수 없다. 기억 수정/삭제는 실행 중 응답을 MEMORY_CHANGED로 취소하고 대기 작업은 새 epoch로 claim한다.

7단계 신규 AI 질문은 고정4096 프로필의 system/framing·출력1024·여유512 확보를 위해 UTF-8 1,600바이트를 초과하면413 CONTEXT_LIMIT으로 거절한다. 현재 질문을 자르지 않는다. 이전 등록 키의 멱등 응답은 기존 계약을 유지한다. 내부 오류 CONTEXT_LIMIT은 재시도 없이 FAILED로 종료한다.

학생 본인 `DELETE /api/v1/ai/sessions/{id}/context` →202 `{status:INVALIDATED}`는 단기 문맥·요약/예약을 무효화하고 비종료 작업을 취소한다. session/원본 메시지는 유지한다. CSRF/소유권 검증과 사용자→session→job 잠금·세대/fence 증가를 적용한다. 타 학생404·교사403이다. 기억 관리 UI 통합은11단계다.

memory/load는 `{history,summary,estimatedTokens,estimator}`를 반환한다. history는 완전한 문답 쌍 최대8개 메시지이며 현재 질문과 함께10개 이하로 제한한다. summary는 지시가 아닌 인용 자료다. save는 서버가 현재 승인 head에서 동일 정책으로 재계산한 요약 후보와 출처 metadata를 stage한다. 실제 provider usage는 worker의 임시 운영 metrics에 내용/식별자 없이 기록한다.

명시 정정 접두사 `정정:`/`정정합니다`의 신규 질문은 등록 시 context reset과 질문/job/Outbox를 같은 트랜잭션으로 처리한다. 해당 세션의 이전 비종료 작업은 취소되고 원본은 유지한다. 이후 정정 답변이 실패/취소되어도 이전 head를 복원하지 않는다. 중복 clientMessageId 재응답은 이 동작을 반복하지 않는다.

외부 prefix `/api/v1`, 내부 prefix `/internal/v1`. 외부는 Spring Boot만 노출한다. JSON은 camelCase, 시간은 UTC ISO-8601, ID는 UUID다. 계약은 구현 단계에서 OpenAPI 및 STOMP schema로 검증한다.

## 공통 계약

Access JWT는 `Authorization: Bearer`로 전달한다. pagination은 `limit` 기본 30/최대 100과 불투명 cursor를 사용한다. 목록 응답은 `{items,nextCursor,hasMore}`다. 에러는 `{code,message,traceId,details}`이며 내부 스택·계정 존재 정보는 숨긴다. 400 입력 오류, 401 인증, 403 역할 제한, 404 비접근 리소스, 409 상태·동일 키 payload 충돌, 413 과대 입력, 429 제한, 503 의존 서비스 장애를 구분한다.

같은 clientMessageId와 같은 정규화 payload는 기존 결과를 반환한다. 다른 payload는 409다. 권한·취소·삭제 검사는 멱등 재응답에도 수행한다. studentId는 클라이언트 입력으로 소유권을 결정하지 않는다.

## REST

공개 환경 endpoint는 `GET /api/v1/system/status`와 `GET /actuator/health`다. 전자는 `{service:"TutorService",status:"UP",phase:"environment"}`, 후자는 상세 정보 없는 health 상태를 반환한다. 2단계 auth/users/relationships, 3단계 일반 chat/presence/notifications 및 STOMP, 4단계 AI sessions/turns/messages와 내부 tutor API를 구현한다. AI 비동기 jobs·기억/RAG는 이후 단계다. 내부 AI 서비스는 호스트 포트를 공개하지 않는다. `/internal/v1/health/ready`는 실제 DB 연결 실패 시 비밀정보 없이503이며 모델 준비 상태와 구분한다.

| Method / path | 입력·결과 | 권한/조건 |
| --- | --- | --- |
| GET /auth/csrf | → {token,headerName}, XSRF-TOKEN cookie | 변경 요청 전 조회 |
| POST /auth/signup | email,password,name,requestedRole?,teacherInvitationToken? → user, 201 | 학생 기본, 선생님은 검증된 단회 가입 초대 필요 |
| POST /auth/login | email,password → accessToken,expiresIn + refresh cookie | 실패 제한 |
| POST /auth/refresh | HttpOnly refresh cookie → 새 access/refresh | Origin/CSRF 확인, 원자 Rotation |
| POST /auth/logout | 현재 family 폐기 → 204 | cookie 제거, WS 종료 |
| GET/PATCH /users/me | 본인 프로필 → user | 역할 변경 금지 |
| DELETE /users/me | {password} 재인증 → 202 {deletionId} | 회원 익명화·관계 회수·모든 세션 즉시 차단 |
| POST /relationships/invitations | recipientId → invitationId | 검증된 선생님, 임의 담당 지정 금지 |
| GET /relationships/invitations | limit?,cursor? → {items,nextCursor,hasMore} | 본인이 보낸/받은 유효한 대기 초대 |
| POST /relationships/invitations/{id}/accept | 승인 → relation | 초대받은 학생 |
| GET /relationships | limit?,cursor? → {items,nextCursor,hasMore} | 본인 활성 담당 관계 |
| DELETE /relationships/{id} | 관계 해제 → 204 | 당사자, 방 접근 회수 |
| GET /presence?userIds=... | 온라인 여부 | 담당 관계 범위, 최대 50 |
| GET /notifications | cursor 목록 | 수신자 본인 |
| PATCH /notifications/{id}/read | 읽음 → 204 | 본인 |
| POST /chat/rooms | relationId → room, 201/기존 200 | 활성 관계 당사자 |
| GET /chat/rooms | 마지막 메시지·unreadCount | 본인·현재 접근 가능 |
| GET /chat/rooms/{id}/messages | beforeCursor 또는 afterCursor → 목록 | 같은 요청에 두 cursor 불가 |
| POST /chat/rooms/{id}/messages | clientMessageId,body,replyToId? → message | STOMP SEND와 같은 서비스 호출 |
| PATCH /chat/rooms/{id}/read | lastReadSeq → read position | 실제 방 상한 이하, 단조 증가 |
| POST /ai/sessions | title? → sessionId,threadId,status | 학생 본인, thread 서버 발급 |
| GET /ai/sessions | 세션 목록 | 학생 본인 |
| GET /ai/sessions/{id} | 세션 상태 | 학생 본인, 4단계 구현 |
| GET /ai/sessions/{id}/messages | cursor → 완성 원본 목록 | 학생 본인 |
| POST /ai/sessions/{id}/turns | → 410 SYNC_AI_REMOVED | 4단계 동기 검증 경로 종료, 신규 messages API 사용 |
| POST /ai/sessions/{id}/messages | clientMessageId,body → 202 {messageId,jobId,status} | OPEN만 질문/job/outbox 원자 등록, 같은 키/내용은 기존 job |
| GET /ai/sessions/{id}/jobs | 최근100개 작업 상태 | 본인, seq 내림차순 |
| GET /ai/jobs/{id} | status,attempt,answerMessageId?,errorCode? | 세션 소유 학생 |
| POST /ai/jobs/{id}/cancel | → terminal job | 이미 SUCCEEDED이면 기존 상태, CANCELLED이면 멱등 |
| POST /ai/sessions/{id}/close | → CLOSED | 새 질문 금지, 활성 작업은 유지 |
| DELETE /ai/sessions/{id} | → 202 deletionId | tombstone·세대 증가 즉시 적용 |
| GET /ai/memories | type?,cursor → 기억·출처·만료 | 학생 본인 |
| PATCH /ai/memories/{id} | value,revision → 새 revision | 학생 본인, stale revision 409 |
| DELETE /ai/memories/{id} | → 204 | 본인, 재추출 suppression 등록 |
| POST /learning/documents | 자료·scope → 202 ingestionId | 학생은 본인 자료, 공용 승인은 운영 절차 |
| GET/DELETE /learning/documents/{id} | 처리 상태 / 삭제 | 소유자·명시적 권한 |
| GET /learning/analysis | 개념별 관찰·출처·불확실성 | 학생 본인, 선생님 자동 공개 없음 |

개별 AI 메시지 수정·삭제는 초기 API에서 제공하지 않는다. 정정은 새 메시지 또는 기억 수정, 대화 제거는 세션 삭제로 처리한다. 추후 도입 시 해당 메시지에서 파생된 요약·체크포인트·기억·그래프까지 무효화해야 한다.

## 2단계 회원·인증 응답 상세

2단계 응답 상세: user는 `{id,email,name,role}`, login/refresh는 `{accessToken,expiresIn:900,user}`다. 로그인·가입은 공통 오류로 처리하며 이름 PATCH는 `{name}`만 허용한다. 모든 변경 요청은 허용 Origin과 GET /auth/csrf로 받은 `X-XSRF-TOKEN`을 함께 요구한다. TUTOR_REFRESH cookie는 HttpOnly/SameSite=Strict, `/api/v1/auth` 경로이며 서버 family 만료는 최초 발급 후14일로 고정한다. 운영 Secure=true, HTTP loopback Compose만 false다. 관계 초대 응답은 `{id,senderId,recipientId,expiresAt}`, 수락/관계는 `{id,teacherId,studentId,status,acceptedAt}`다. 관계/초대 목록은 UUID 오름차순의 불투명 cursor를 사용한다. 입력 정책·선생님 검증은 [AUTH_DESIGN](AUTH_DESIGN.md)을 따른다.

## STOMP

3단계 구현 상세는 [CHAT_IMPLEMENTATION](CHAT_IMPLEMENTATION.md)을 따른다. `POST /chat/rooms`는 `{relationId}`에 대해 신규201/기존200과 RoomView를 반환한다. RoomView는 id/relationId/teacherId/studentId/partnerName/lastSeq/lastReadSeq/peerReadSeq/unreadCount/lastMessage를 포함한다. 메시지 목록은 공통 items/nextCursor/hasMore와 beforeCursor/afterCursor를 추가 반환한다. `GET /chat/rooms`, `/notifications`는 cursor/limit을 사용하고 presence는 userId/online 배열을 반환한다. 알림은 id/roomId/messageId/type/readAt/createdAt이다.

STOMP 구독에 receipt를 요청하면 실제 사용자 목적지 구독 처리가 끝난 뒤 RECEIPT를 반환한다. 이는 구독 준비 확인이며 DB 저장 확인이 아니다. SEND 성공은 CHAT_MESSAGE/CHAT_READ 이벤트와 원본 조회로 확인하고 앱 오류는 본인 errors queue의 code/traceId로 받는다. protocol/인가 오류는 원문·토큰 없는 STOMP_REJECTED ERROR 후 연결을 닫는다. 메시지 DTO에는 clientMessageId도 포함한다. 기본 STOMP ACK 모드는 auto다.

WebSocket endpoint `/ws`. 브라우저는 STOMP CONNECT header에 access token을 넣는다. URL query에 token을 넣지 않는다. CONNECT에서 JWT 검증, SEND/SUBSCRIBE 시 리소스 권한 재검사, 만료 시 연결 종료·재연결한다. 허용 Origin만 handshake 가능하다.

| 구분 | destination | payload |
| --- | --- | --- |
| SEND | /app/chat/rooms/{id}/messages | REST와 같은 clientMessageId,body,replyToId |
| SEND | /app/chat/rooms/{id}/read | lastReadSeq |
| SUBSCRIBE | /user/queue/events | 본인 메시지·읽음·알림·AI 상태·preview |
| SUBSCRIBE | /user/queue/errors | requestId,code,message |

초기에는 사용자 전용 queue로만 전송하여 임의 방 topic 구독을 막는다. generic `/topic/**`, `/queue/**` 구독과 broker prefix로의 클라이언트 SEND는 거절한다. 사용자 queue도 principal과 현재 리소스 권한을 기준으로 라우팅한다. 구독 후 관계 해제 시 연결/구독을 정리하고 fanout 시 재검사한다.

이벤트 envelope: `{eventId,type,resourceId,occurredAt,version,payload}`. 일반 메시지 payload는 `{id,roomId,roomSeq,senderId,body,replyToId,createdAt}`. AI preview는 `{jobId,attempt,seq,delta,provisional:true}`, final은 `{jobId,messageId,messageSeq,status:"SUCCEEDED"}`다. final 수신 시 DB 메시지를 기준으로 임시 조각을 치환한다. STOMP RECEIPT는 DB 저장 확인으로 취급하지 않는다.

## 내부 서비스·큐 계약

현재5단계는 [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)을 따른다. 별도 Python ai-worker가 Redis Streams를 소비하고 Spring의 claim/heartbeat/preview/result/failure를 호출한다. 내부 worker JWT는 FastAPI용과 다른 키·iss/aud/sub/scope 및 bodyHash/최대30초를 확인한다. FastAPI의4단계 tutor/model 내부 인증 경로는 개발·진단용으로 유지하며 외부 turns 동기 경로는410이다. 기억 commit과 FastAPI control/cleanup은6단계 이후의 계약이며 현재 worker 제어는 DB 검증과 heartbeat/preview 거절로 수행한다.

서비스 인증은 별도 짧은 수명 JWT(aud/iss/scope 확인) 또는 mTLS다. 외부 access token을 내부 권한으로 재사용하지 않는다.

| Endpoint / 대상 | 의미 |
| --- | --- |
| POST Spring /internal/v1/ai/jobs/{id}/claim | 정규 작업 입력·generation·contextMemoryEpoch·attempt·fence·lease·서버 소유 student scope 반환. 선행 작업 미종료 409 |
| POST Spring /internal/v1/ai/jobs/{id}/heartbeat | fence/attempt 조건부 lease 갱신, 취소·삭제 신호 반환 |
| POST Spring /internal/v1/ai/jobs/{id}/result | generation,contextMemoryEpoch,attempt,fence,resultHash,body,candidateCheckpoint → 조건부 원자 수락 |
| POST Spring /internal/v1/ai/jobs/{id}/failure | 재시도 가능/불가능 오류, 상태 조건부 전이 |
| POST Spring /internal/v1/ai/jobs/{id}/preview | workerId,generation,attempt,fence,seq,delta(최대256 UTF-8바이트) →204, 이전seq 멱등/빈 seq 간격409 |
| GET Spring /internal/v1/ai/metrics | worker 인증, 상태·pending Outbox/cleanup·stale lease·DLQ 집계 |
| POST Spring /internal/v1/ai/memories/commit | extraction source,epoch,revision,출처·범위 검증 후 게시 |
| POST FastAPI /internal/v1/ai/control | jobId,generation,controlId,cancel/delete 신호. DB 상태가 최종 권위 |
| POST FastAPI /internal/v1/ai/cleanup | cleanupId,subject,generation → 멱등 정리 상태 |
| GET FastAPI /internal/v1/health/ready | 설정·모델·저장소 readiness, 비밀정보 제외 |

Streams job event는 `{schemaVersion:1,eventId,jobId}` 중심이며 본문·JWT·기억은 넣지 않는다. duplicate event도 claim에서 상태 확인한다. 동일 result key+hash 재제출은 기존 결과, 다른 hash는 409. 폐기된 fence·취소·삭제 결과는 게시하지 않고 discarded 원인만 기록한다. preview 수신도 job 상태·generation을 확인한다. 내부 payload는 크기 제한·schema 검증·서비스 scope를 적용한다.

5단계 claim 입력은 `{workerId}`, terminal/삭제 작업은204, 선행 미종료·유효 실행/재시도 대기는409다. 수락 시 `{jobId,generation,attempt,fence,leaseUntil,input:{sessionId,threadId,turnId,fence,history,question}}`을 반환한다. 이후 heartbeat는 `{workerId,generation,attempt,fence}`, result는 여기에 body/resultHash, failure는 errorCode를 추가한다. errorCode는 MODEL_UNAVAILABLE/MODEL_TIMEOUT/INVALID_OUTPUT만 허용한다. 아직 memory epoch·candidate checkpoint는 받지 않는다. JobView는 `{jobId,sessionId,seq,status,attempt,fence,generation,answerMessageId,errorCode}`이며 삭제 세션에서는 조회404다. cancel은 terminal 상태를 바꾸지 않는다.

AI_PREVIEW payload는 `{jobId,generation,attempt,fence,seq,delta,provisional:true}`, AI_FINAL은 JobView다. final은 커밋한 Outbox ID를 eventId로 사용한다. 클라이언트는 preview를 원본 메시지로 저장하지 않고 terminal/삭제에서 제거한다. DB 이력과 job 상태가 재접속 복구 기준이다.

## 6단계 내부 기억 계약

5단계 claim의 history 필드는6단계부터 빈 배열이다. worker는 `/internal/v1/ai/jobs/{id}/memory/load`에 Execution(workerId/generation/attempt/fence)을 POST하여 `{history}`를 받는다. 만료/키 유실은 빈 배열이며 원본 재수화는 하지 않는다. 답변 생성 후 `/memory/save`에 Execution+body/resultHash를 보내 `{checkpointId}`를 받고, 같은 ID를 기존 `/result`에 포함한다. DB candidate의 attempt/fence/answer hash가 일치해야 답변과 head를 함께 수락한다. 내부 호환 호출의 checkpointId 생략은 head를 승격하지 않는다. 신규 worker는 항상 저장 단계를 수행한다. memory epoch는 장기 기억 단계까지 받지 않는다.

Spring은 FastAPI `/internal/v1/ai/memory/{job}/load|save`에 별도 tutor:memory scope의 내부 JWT를 사용한다. save의 question은 Spring이 DB 원본에서 결정한다. FastAPI는 제한 DB 함수로 실행을 다시 잠금/검증한다. stale/취소/삭제409, 의존성 장애503이다. 외부 Access token은 사용할 수 없다. FastAPI ready는 DB와 checkpoint Redis/index 준비를 확인한다.
