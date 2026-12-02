# 4단계 AI 기본 채팅 구현 계약

이 문서는4단계 시점 기록이다. 5단계부터 동기 turns는410으로 종료하고 [AI_ASYNC_DESIGN](AI_ASYNC_DESIGN.md)의 비동기 messages/jobs·worker·취소/삭제·스트리밍 계약을 사용한다. 기존 원본은 보존한다.

TUT-7/TUT-47~52, WBS04.01~04.06. Java21과 기존 회원·일반 채팅을 유지한다. 학생 전용 AI 세션을 일반 채팅 테이블·Outbox와 분리한다. Python에는 원본 DB 읽기 권한을 부여하지 않는다.

## 요청·저장과 단계 경계

`POST /api/v1/ai/sessions`는 서버가 session/thread UUID를 발급한다. 목록·단일 세션·메시지는 인증된 학생 본인만 조회한다. title은80자, 질문은 UTF-8 2,000바이트다. 선생님은403, 타 학생 리소스는404다. 세션 상태 OPEN/CLOSED이며 close 후 질문 등록을 금지한다.

4단계는 개발 검증용 `POST /ai/sessions/{id}/turns` 동기200 API다. `{clientMessageId,body}`만 허용하며 미래의202 messages/job API와 구분한다. 사용자→세션 잠금 아래 질문·turn RUNNING·lease/fence와 요청 Outbox를 원자 저장하고 트랜잭션을 종료한다. 동일 키/다른 내용409, 성공한 같은 키는 기존 답변, 같은 thread 실행 중409다. 만료되거나 실패한 turn의 명시적 같은 키 재시도만 새 fence를 발급한다. 다른 질문 시작 시 만료된 turn은 FAILED로 확정한다. 원본 질문은 중복 저장하지 않는다.

DB 잠금 없이 내부 모델을 호출하고 사용자→세션→turn 순서로 다시 잠가 현재 fence·유효 lease·활성 계정·소유권을 검사한다. CLOSED는 기존 실행 결과 저장을 허용한다. 답변1건·turn SUCCEEDED·완료 Outbox를 같은 트랜잭션에 커밋한 뒤 REST로 반환한다. 늦은 결과는 저장하지 않는다. 실패 코드는 제한된 값만 저장하며 모델 오류/timeout은503이다. 외부 연결 이탈은 세션 삭제/취소가 아니다. 프로세스 장애 후 자동 작업 재개는5단계 범위이고 이번 단계는 명시적 재시도로 복구한다.

V4의 `aichat.ai_sessions`, `ai_turns`, `ai_messages`, `ai_outbox_events`를 사용한다. ai_outbox는4단계에서 DB에만 기록하며 실시간 relay/Redis Streams 비동기 전달은5단계에서 추가한다. REST 결과는 커밋 이후에만 반환한다. 일반 채팅 Outbox의 CHAT 제약을 변경하지 않는다. 세션 삭제/취소 API는5단계에서 generation/tombstone과 함께 추가한다. 계정 탈퇴 후 결과 저장은 거절한다.

## 내부 인증·컨텍스트·Agent

Spring→FastAPI `POST /internal/v1/ai/tutor`는 외부 Access와 다른 무작위32바이트 키의 HS256 JWT를 사용한다. iss=tutor-spring, aud=tutor-ai, scope=tutor:generate, sub=tutor-backend, jti, iat/nbf/exp(최대30초), 요청 SHA256을 검증한다. body는 session/thread/turn UUID·fence·서버가 조회한 이 세션의 최근 완료된 문답 최대2쌍·현재 질문이다. 사용자 ID·thread 입력을 외부에서 신뢰하지 않는다. 입력 extra 필드는 거절하고 총16KB 이하로 제한한다. 요청/응답 body·JWT를 로그에 남기지 않는다.

LangGraph는 입력→튜터 생성→출력 검증의 고정 노드로 실행하며 도구·체크포인터·기억/RAG를 연결하지 않는다. 컨텍스트는 이 AI 세션의 완료 원본만 최대2쌍/총600바이트로 제한한다. 이는6~7단계 기억·요약/정확 토큰 예산 구현을 대신하지 않는다. 출력은 비어 있지 않은 UTF-8 8,000바이트 이하 문자열만 수락한다.

FastAPI는 프로세스당 생성1개를 허용하고 추가 요청은503으로 즉시 거절한다. Ollama timeout90초, Spring95초, DB lease120초를 초기값으로 사용한다. num_ctx4096·num_predict256·temperature0·reasoning=false, 태그와 digest를 서버 설정으로 고정·검사한다. 모델 readiness는 별도 인증된 상태 조회이며 DB health는 모델이 없어도 유지한다. CI는 결정적 가상 Ollama를 사용하고 로컬에서 실제 한국어 질의·digest·num_ctx·메모리·지연·동시성1을 별도 측정한다. 가상 모델 결과를 실제 품질 통과로 보고하지 않는다.

## 검증과 운영 경계

동시 같은 키/다른 키, lease 만료 뒤 오래된 결과, 탈퇴 경합, 같은 키 재시도, 모델 오류/timeout/출력 오류, 서비스 JWT aud/scope/hash/만료·외부 토큰 거절, 학생 범위·서버 thread·이력 cursor·일반 채팅 AI 유입 금지를 검증한다. CI는 기존 인증·채팅·환경 회귀를 유지한다. 화면은 학생에게만 AI 상담을 제공하고 요청 중/실패·재시도·저장 이력을 표시한다. 운영 배포·부하·학습효과·기억/RAG 성능은 이번 완료에 포함하지 않는다.

API 근거: [LangGraph StateGraph](https://reference.langchain.com/python/langgraph/graph/state/StateGraph), [LangChain ChatOllama](https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama), [Ollama API](https://github.com/ollama/ollama/blob/main/docs/openapi.yaml). 실제 잠금 버전과 고정 모델의 실행 결과를 최종 검증한다.
