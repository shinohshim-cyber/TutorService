# 9단계 Vector RAG 구현 계약

2026-12-02, Java21, TUT-12/WBS09.01~09.06/TUT-80~85. 8단계 PR9 이후 범위이며 GraphRAG는10단계다.

## 자료와 수집

외부 진입점은 Spring이다. 학생 본인 TXT/PDF만 업로드하며 owner는 인증 주체로 결정한다. 공개 자료/임의 URL/교사의 대리 업로드/일반 채팅 자동 수집은 제공하지 않는다. 소유자가 특정 활성 학생에게 명시적으로 부여한 grant만 공유한다. 본인/유효 grant 이외 문서는 목록·원문 청크·검색·인용에서404다. 기존 교사 관계를 자료 공유 권한으로 추론하지 않는다.

초기 업로드는 JSON의 filename/mediaType/contentBase64와 clientDocumentId다. 원본128KiB·UTF-8 추출 본문32KiB·PDF20페이지·청크100개·학생 문서30개 상한. 확장자/MIME/시그니처·UTF-8·빈 텍스트·제어문자/민감정보를 검사한다. PDF는 실행/네트워크 기능 없이 별도 제한 subprocess에서 읽고10초 timeout/메모리 상한을 적용한다. 암호화·첨부/JavaScript/실행 동작·스캔 이미지 전용 자료는 거절한다. OCR/표·수식 복원은 지원하지 않는다. 저장 경로에 원래 파일명을 사용하지 않고 원본은 PostgreSQL bytea다.

자료는 UPLOADED→PROCESSING→READY/FAILED, 삭제는 DELETED다. (owner,clientDocumentId)+checksum/content metadata 멱등성을 확인한다. replace/reindex는 revision+fence 증가·구 revision 검색 즉시 차단·후보 청크 정리·새 작업을 원자 등록한다. Spring durable DB 작업/lease/시도3회/10분으로 유실·재시작을 처리한다. 네트워크/파서/임베딩 호출은 DB 잠금 밖이며 같은 revision/fence만 staging 청크와 READY를 게시한다.

## 청킹과 임베딩

페이지/절 제목을 보존하고 한 청크 최대500 UTF-8바이트, overlap80 UTF-8바이트를 초기 고정한다. 이는 tokenizer의 정확한500 tokens가 아니라 보수적인 byte 상한이다. 한글/이모지 UTF-8 경계를 보존하며 원문 offset/page/ordinal/hash를 기록한다. 원문에 없는 요약을 만들지 않는다.

bge-m3:latest digest7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab, vector(1024), cosine exact top5다. Ollama /api/tags digest·/api/show context를 확인하고 /api/embed truncate=false로 명시한다. 유한·비영벡터·1024차원·응답 개수·입력 상한을 검사한다. 프로필/청커 버전/모델 digest를 문서/청크에 기록하며 다른 프로필은 섞지 않는다. 모델 변경은 별도 새 프로필/마이그레이션으로 평가 후 전환한다. 현재 재인덱싱은 고정 프로필의 새 revision이다.

FastAPI는 내부 tutor:rag JWT로 parse/embed만 수행하고 업무 테이블을 읽지 않는다. 파싱/임베딩은 명시 timeout·동시성1이며 기본9개 Compose 서비스를 유지한다. Spring의 별도 스케줄러가 DB 작업을 claim한다. 자료 없는 AI 상담은 임베딩 호출 없이 기존 경로를 유지한다.

## 검색·문맥·인용

질문 임베딩 이후 PostgreSQL 쿼리 단계에서 READY/current revision/profile·owner/유효 grant·활성 계정을 제한한 뒤 cosine top5를 계산한다. ANN 이후 ACL 필터 방식은 사용하지 않는다. 서버 범위로만 조회하며 LLM/클라이언트의 student/thread/filter를 신뢰하지 않는다. 후보가 없으면 자료 없는 일반 설명으로 fallback하고 인용을 만들지 않는다. 임베딩 의존성 장애는 실패로 표시하며 ACL 우회로 fallback하지 않는다.

AI 작업은 선택한 문서/chunk/revision을 attempt/fence별 job_refs에 기록한다. FastAPI load/save 및 최종 결과 관문은 현재 자료/권한을 다시 검사한다. RAG는 인용 데이터로만 전달하고 고정 system 지침에 합치지 않는다. 입력2560 예산에 자료/기억/요약/최근 window를 함께 포함한다. 선택 자료→장기 기억 순서로 줄인 뒤 기존 단기 문맥 정책을 적용한다. 자료 label은 현재 요청의 [자료1]..[자료5]이며 서버가 허용한 label만 최종 저장한다. 이전 답변 label은 새 프롬프트에서 제거한다. 인용 메타데이터는 모델 문자열이 아닌 서버의 현재 job ref에서 조회하며 원문 청크를 권한 재검증 후 확인한다. 출처 ID 유효성은 의미적 근거 일치의 보장을 대신하지 않으므로 품질 fixture를 별도로 평가한다.

## 변경·삭제·잠금

RAG 변경 트랜잭션은 공통 advisory mutation lock→영향 사용자 UUID순→memory control UUID순→문서→session/job 순서다. 모델 호출 중에는 잠그지 않는다. 일반 AI/기억 경로는 기존 사용자→control→session→job 순서를 유지하고 자료 관문은 행 잠금 없는 현재성 검사를 한다. delete/replace/reindex·grant 회수/추가는 영향 학생 epoch를 올리고 모든 head/진행 답변을 무효화한다. owner 탈퇴 자료는 즉시 검색/인용 차단 후 원본/벡터를 정리하며 공유 학생도 파생 문맥을 무효화한다. 삭제 문서는 tombstone으로 유지하여 늦은 파서/임베딩 결과를 거절한다. 공유 해제는 이미 정당하게 전달한 원본 대화 자체를 소급 삭제하지 않으며 이후 검색/인용 조회·생성 문맥을 차단한다. 원본 대화 삭제는 별도 기존 API다.

## 검증과 완료

### 2026-12-03 로컬 메모리 보완

실제 검증에서 두 모델의 동시 상주로 Windows 메모리/페이징 부족이 발생했다. 초기 Compose 단일 호스트에서는 ai-service와 ai-worker가 같은 model-lock-data 볼륨의 Linux flock을 사용해 모델 호출을 직렬화한다. 잠금은 프로세스 종료 시 커널이 해제하며 업무 thread/fence/epoch 보장을 대체하지 않는다. 호출 전 고정된 두 프로젝트 모델을 unload하고 완료/취소 후 다시 unload해 동시 상주를 막는다. 모델 파일은 유지한다. 임베딩 전체50초·생성 기존90초 안에서 잠금 대기/호출을 제한하고 기존 DB 재시도/heartbeat를 유지한다. 이 설정은 단일 호스트 초기 자원 정책이며 외부 Ollama 클라이언트·다중 호스트의 동시 실행을 제어한다고 주장하지 않는다. 운영 자원 스케줄링은12단계다.

근거: [Ollama keep_alive](https://docs.ollama.com/faq), [embedding API](https://docs.ollama.com/api/embed). 로컬 empty generate/embed와 keep_alive=0 후 /api/ps의 loaded models0을 확인했다. 실제 모델 재검증 전에는 메모리 문제 해결을 완료로 기록하지 않는다.

TXT/PDF·형식/크기/timeout·원문 청킹·중복/replace/restart·차원/모델 혼합·게시 rollback/삭제 경합·공유/회수/탈퇴·직접 stale saver·주입/가짜 label/자료 없음·recall@5/인용 정확도·실제 bge-m3/gemma4 및 화면을 검증한다. 작은 fixture의 측정과 운영 p95/SLA를 구분한다. 필수 CI 성공·develop 병합 이후 Jira 완료 처리한다.

근거: [Ollama embedding API](https://github.com/ollama/ollama/blob/main/docs/api.md), [pypdf 추출과 메모리 제한](https://pypdf.readthedocs.io/en/latest/user/extract-text.html), [pgvector](https://github.com/pgvector/pgvector).
