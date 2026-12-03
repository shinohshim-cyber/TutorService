# 데이터베이스 설계

11단계는 신규 migration이 없다. learning overview가 기존 aichat session/job, memory 원본/유효 출처, rag ACL/자료·개념 관찰을 인증 학생 범위로 집계한다. 기본 페이지 크기를 전체 통계로 사용하지 않으며 삭제/삭제 중 상담은 제외한다. 최근7일은 Asia/Seoul의 질문 등록 날짜별 현재 완료 여부다. 분석 테이블/AI 파생 기억·일반 채팅 수집을 만들지 않는다.

10단계 Flyway V11은 rag.graph_concepts/prerequisites, graph_observations(기억 revision/confidence/TTL), graph_scopes(단조 version/token/dirty/lease/tombstone), graph_state(store 식별·audit cursor), job_graph_contexts/observations(attempt/fence)를 추가한다. 원본 source trigger가 같은 PG 트랜잭션에서 dirty를 기록한다. source가 삭제돼도 scope tombstone과 실행 참조의 부정 검사를 유지한다. observation_valid와 job_memory_valid는 현재 기억·출처·만료·계정 범위를 검사한다. Neo4j 스키마는 별도 V001 Cypher/checksum ledger이며 시작 시 자동 DDL을 하지 않는다. 상세 [구현 계약](GRAPH_RAG_IMPLEMENTATION.md).

9단계 V10은 rag.documents(owner/client 멱등·raw bytea/checksum/revision/profile·상태/fence/lease/시도/기한), grants, chunks(페이지/절/offset/ordinal/본문/hash/vector1024/profile), job_refs(실행 attempt/fence/노출 label 순서)를 추가한다. rag.accessible은 현재 활성 계정/owner·grant를 검사하고 검색은 이 ACL을 먼저 적용해 exact cosine·같은 본문 hash 제거·top5를 수행한다. job_memory_valid는 기존 기억과 RAG 출처/ACL/revision을 함께 검사한다. 삭제 document tombstone은 유지하고 raw/청크/벡터를 제거한다. tutor_ai의 rag 테이블 SELECT/default 권한을 회수한다. 이전 migration은 변경하지 않는다.

8단계 V9는 memory.student_controls·memories·sources·suppressions·changes·staging·job_refs와 AI job/head epoch, 추출 lease/fence/cursor/deadline·CLOSED 이벤트를 추가한다. 출처는 성공한 AI USER 원문만 연결하고 일반 chat 테이블은 참조하지 않는다. 삭제/만료 값은 NULL, 감사에는 value_hash만 남긴다. memory.source_valid/job_memory_valid와 checkpoint_scope/guard가 세대·계정·현재 기억 revision/수명을 검증한다. tutor_ai는 memory 테이블 SELECT 권한이 없고 제한 함수만 사용한다. 기존 V1~8은 변경하지 않는다. [LONG_MEMORY_DESIGN](LONG_MEMORY_DESIGN.md)을 따른다.

7단계 V8은 ai_context_events(압축/정정/fallback/reset·출처 범위/refs/hash·revision·추정 사용량·valid)와 ai_extraction_reservations(RESERVED/INVALIDATED)를 추가한다. 승인 head config.context_meta의 서버 생성 메타데이터를 답변 수락 트랜잭션에서만 기록한다. 추출 예약은8단계 실제 추출 완료가 아니다. 세션 삭제/문맥 reset/명시 정정은 이전 이벤트와 예약을 무효화한다. checkpoint_guard는 잠금/권한을 유지하고 서버 jobSeq를 반환한다. V1~7은 수정하지 않는다.

6단계 V6은 ai_context_heads(session PK/세대/config/최종 완료/절대 만료), ai_checkpoint_candidates(job PK/attempt/fence/config/answer hash)를 추가한다. V7은 원본 정리와 별개인 ai_checkpoint_cleanup ledger 및 조건부 완료 함수를 추가한다. 답변 수락과 head 승격은 같은 트랜잭션이며 terminal 후보와 삭제 head는 DB에서 정리한다. tutor_ai에는 원본 SELECT/업무 UPDATE 대신 검색 경로를 고정한 checkpoint_scope/guard/stage/sessions/swept SECURITY DEFINER 함수의 EXECUTE만 부여하고 PUBLIC 권한을 회수한다. 함수가 사용자→session→job을 잠그고 세대·lease·worker·tombstone을 재검사한다. 실제 열/검증은 [SHORT_MEMORY_DESIGN](SHORT_MEMORY_DESIGN.md)을 따른다. 아래 장기 기억/RAG 등은 후속 목표다.

V5는 aichat.ai_jobs, ai_tombstones, ai_cleanup, ai_dead_letters와 세션 generation/next_job_seq/active_job, AI Outbox 전달 상태/lease를 추가한다. V4 원본은 보존하고 기존 Outbox는 DELIVERED로 전진 처리하여 과거 질문이 재실행되지 않도록 한다. 새 job.id는 turn.id와1:1, (session_id,seq) UNIQUE이고 answer_id는 원본 삭제 시 SET NULL이다. 세션 행이 thread의 active job·단조 fence를 소유한다. terminal/삭제/재시도와 결과는 같은 행 잠금 순서로 처리하며 실제 시간 비교는 clock_timestamp()를 사용한다. 삭제 원본은 cleanup에서 정리하되 tombstone/terminal ID는 재실행 방지용으로 보존한다. 상세 계약은 [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)이다.

상태: 단계별 구현 중. V1은 확장·schema·권한, V2는 회원/관계, V3는 일반 채팅·공통 Outbox/알림, V4는 aichat.ai_sessions/ai_turns/ai_messages/ai_outbox_events를 생성한다. 기억/RAG 및 비동기 jobs는 이후 단계다. PostgreSQL은 업무·게시 상태의 단일 원본이다. PK는 서버 생성 UUID, 시간은 timestamptz를 사용한다.

4단계 AI 기본 테이블은 [AI_BASIC_DESIGN](AI_BASIC_DESIGN.md)을 따른다. ai_sessions는 학생·서버 thread·OPEN/CLOSED·next_seq·active_turn·fence·lease_until을 소유한다. ai_turns는 `(session_id,client_message_id)` UNIQUE와 요청 hash, RUNNING/SUCCEEDED/FAILED, fence를 가진다. ai_messages는 `(session_id,message_seq)` 및 `(turn_id,role)` UNIQUE로 질문/답변 중복을 막는다. ai_outbox_events는 `(turn_id,type,fence)` UNIQUE의 요청·완료·실패 메타데이터이며4단계에는 DB 기록만 수행한다. 아래 jobs/세대/기억 관련 열은5단계 이후 목표 모델이며 V4 적용 완료와 혼동하지 않는다.

## PostgreSQL 엔티티

| 테이블 | 주요 열 | 제약/인덱스 |
| --- | --- | --- |
| users | id, normalized_email, password_hash, name, role, status, session_version, created_at | email UNIQUE, role STUDENT/TEACHER, status ACTIVE/DELETED, 탈퇴 시 version 증가·익명화 |
| teacher_signup_invitations | id, normalized_email, digest, verified_by, expires_at, consumed_at | 운영자 발급·email 귀속·SHA256 digest UNIQUE·단회 소비 |
| account_deletions | id, user_id, created_at | user UNIQUE, 회원 삭제 완료 기록; 대화 등 파생 데이터 정리는 후속 단계에서 연동 |
| teacher_student_relations | id, teacher_id, student_id, status, invitation_id, accepted_at | 활성 쌍 partial UNIQUE, invitation UNIQUE/FK, ACTIVE/REVOKED, 역할 교차 검증 |
| relationship_invitations | id, sender_id, recipient_id, expires_at, consumed_at | 수신 학생의 인증된 UUID로 단회 수락, 승인된 선생님만 발급; bearer 초대 토큰 없음 |
| notifications | id, recipient_id, type, room_id, message_id, read_at, source_event_id, created_at | (recipient_id, source_event_id) UNIQUE, 온라인 여부와 무관한 원본 |
| chat_rooms | id, teacher_id, student_id, relation_id, next_seq, created_at | relation_id UNIQUE. 활성 관계 쌍 UNIQUE와 조합해 방 중복 방지. 재연결은 새 관계/방 |
| chat_members | room_id, user_id, last_read_seq | (room_id,user_id) PK, 읽음 단조 증가 |
| chat_messages | id, room_id, sender_id, client_message_id, request_hash, room_seq, reply_to_id, body, created_at | 멱등·seq UNIQUE, reply와sender는 같은 방 복합 FK, body UTF-8 8,000바이트 CHECK. 개별 수정/삭제 API 없음 |
| ai_sessions | id, student_id, thread_id, status, generation, next_job_seq, next_message_seq, last_completed_at, deleted_at | thread_id UNIQUE, 상태 OPEN/CLOSED/DELETING/DELETED |
| ai_messages | id, session_id, message_seq, role, body, job_id, client_message_id, request_hash, created_at | (session_id,message_seq) UNIQUE, assistant job_id partial UNIQUE, user (session_id,client_message_id) partial UNIQUE |
| ai_jobs | id, session_id, seq, type, status, generation, context_memory_epoch, attempt, fence, lease_until, deadline_at, result_hash, error_code | (session_id,seq) UNIQUE, (session_id) active lease partial UNIQUE, 질문당 generation job UNIQUE |
| ai_thread_leases | session_id, current_job_id, fence, lease_until | session_id PK, fence 단조 증가 |
| ai_context_heads | session_id, generation, committed_attempt_ns, checkpoint_id, version | session_id PK, 결과 수락 때 CAS 게시 |
| outbox_events | id, room_id, message_id?, actor_id, room_seq, type, status, lease_token, lease_until, available_at, attempts, published_at | 3단계 CHAT_MESSAGE/CHAT_READ 전용. PENDING/PUBLISHING/SENT/DELIVERED, SKIP LOCKED·lease 재시도. 본문 없음 |
| processed_events | consumer, event_id, processed_at | (consumer,event_id) PK, 재전달 기간 이상 보관 |
| long_term_memories | id, student_id, type, value, confidence, salience, status, revision, memory_epoch, valid_from, expires_at, deleted_at | (student_id,status,expires_at) 인덱스, 낙관적 잠금 revision |
| memory_sources | memory_id, message_id, session_id, generation, source_revision | 출처 추적, 삭제 source 재참조 금지 |
| student_memory_controls | student_id, memory_epoch, updated_at | 수정·삭제 시 epoch 증가, 오래된 extraction commit 거절 |
| memory_suppressions | id, student_id, source_id, fingerprint, reason, created_at | 삭제·정정 사실 재추출 차단용 최소 메타데이터 |
| documents | id, owner_id, scope, status, revision, checksum, storage_ref | scope PUBLIC_APPROVED/STUDENT_PRIVATE, 권한 검증된 자료만 검색 |
| document_grants | document_id, student_id, revoked_at | 문서별 허용 범위, 회수 시 검색 즉시 차단 |
| document_chunks | id, document_id, revision, ordinal, text, embedding, embedding_model, embedding_version | (document_id,revision,ordinal) UNIQUE, vector(1024) 초기 후보 |
| student_concept_observations | id, student_id, concept_id, evidence_id, confidence, revision, expires_at | 그래프 투영의 원본·검증·삭제 추적 |
| cleanup_jobs | id, subject_type, subject_id, generation, status, attempts, next_retry_at | checkpoint/memory/vector/graph 정리 재시도 |
| deletion_tombstones | subject_type, subject_id, invalid_generation, deleted_at | 삭제 차단 원본, 재시도·백업 복원보다 오래 유지 |

방별 순번은 방 행 잠금으로 할당하여 커밋 순서를 고정한다. AI seq도 session 행 잠금으로 할당한다. 단순 시각 정렬·UUID 정렬로 메시지 순서를 추정하지 않는다. 본문 크기 제한, FK, NOT NULL, CHECK 상태 제약을 마이그레이션에서 구체화한다.

## 저장소별 소유권

Spring이 users/chat/ai_jobs/ai_messages/lease/context head/outbox의 유일한 writer다. Python SQLAlchemy는 허용된 기억·RAG 조회와 staging만 담당한다. 기억 게시·정정·삭제는 Spring의 조건부 commit 관문을 거친다. Python DB 계정에는 일반 채팅 테이블 읽기 권한을 주지 않는다. schema owner, Spring, worker, migration 계정을 분리한다.

Flyway가 전체 PostgreSQL 스키마를 관리한다. JPA와 SQLAlchemy는 생성·자동 변경을 하지 않는다. pgvector 확장 설치 권한은 migration 계정에 한정한다. 버전 파일은 적용 후 수정하지 않고 전진 마이그레이션을 추가한다. 로컬 초기화와 운영 데이터 변경을 구분하고 데이터 유실 롤백 대신 복구·보상 계획을 작성한다.

로컬 서버 초기 부트스트랩은 `infra/postgres/001-create-roles.sh`가 runtime 로그인 계정만 생성한다. 업무 schema·확장·객체 권한과 이후 테이블 변경은 backend Flyway migration에서 관리한다. Spring 일반 datasource는 tutor_app, Python은 tutor_ai이며 migration용 관리자 연결과 분리한다.

## Redis

일반 채팅은 `tutor:chat:events`에 eventId만 보낸다. consumer group `chat-v1`/고정 `spring-single`은 단일 replica용이며 DB DELIVERED/processed 기록 뒤 ACK하고 해당 entry만 삭제한다. AI 작업 stream·outbox는5단계에서 분리 설계하며 CHAT 스키마/체크 제약에 AI payload를 넣지 않는다.

| 용도 | 키/정책 |
| --- | --- |
| Refresh | tutor:auth:family:{UUID} hash → uid/ver/exp/revoked 및 t:{HMAC digest}=ACTIVE/USED. Lua 원자 Rotation/replay 폐기, 절대14일 EXPIREAT 고정, 원문 없음 |
| Presence | presence:{user}:{connection} → heartbeat, TTL 60초 후보. 20초 heartbeat, 하나라도 활성일 때 online |
| Queue | tutor:jobs + consumer group, pending reclaim, DLQ, result/notification 이벤트 |
| Checkpoint | 라이브러리 키는 adapter가 관리, thread+generation+attempt namespace 사용. raw 사용자 ID를 키로 받지 않음 |
| Preview | job/attempt별 stream, seq, 제한된 길이·TTL. DB 원본 아님 |

큐·인증 Redis는 AOF/noeviction으로 운영한다. Checkpoint 전용 Redis는 JSON/검색 기능과 TTL/pin을 검증한다. Refresh family Lua script와 checkpoint cleanup에 필요한 최소 ACL만 부여한다.

## Neo4j

Concept(id, curriculumVersion), DocumentChunk(id, revision), Student(id), Observation(id, studentId, evidenceId, revision)를 정의한다. PREREQUISITE_OF, EXPLAINS, HAS_OBSERVATION, ABOUT 관계를 사용한다. Concept 식별자와 Observation 식별자는 UNIQUE constraint를 둔다. 학생별 관찰은 원본 observation 이벤트의 멱등 투영으로 생성하며 일반 채팅에서 추출하지 않는다. 학생 노드 삭제·출처 삭제는 해당 파생 노드/관계까지 정리한다.

## 보관 및 인덱스

장기 기억 90~365일은 MEMORY_POLICY를 따른다. 원본 메시지·계정·자료·백업 보관 기간은 아직 미확정이며 출시 전 결정한다. 임의로 영구 보관하지 않는다. 삭제 요청은 먼저 조회·생성 경로를 차단하고 비동기 물리 정리를 추적한다. 백업은 만료·복원 재삭제 정책을 적용한다.
pgvector HNSW는 데이터 규모와 ACL 필터 후 recall을 측정한 뒤 사용한다. 초기 소규모는 exact cosine 검색으로 시작한다. embedding 모델·차원 변경은 새 열/테이블·재임베딩·전환 마이그레이션으로 처리한다.
