# 7단계 Context Engineering 구현 계약

2026-12-02, TUT-10/WBS07.01~07.05/TUT-68~72. Java21·6단계 승인 head/24h·DB 잠금·삭제 관문을 유지한다. 장기 기억 추출 실행·RAG는8단계 이후다.

## 예산과 입력

고정 gemma4:e2b의 model limit와 실제 num_ctx4096 중 작은 값을 사용한다. 출력 reserve1024(실제 생성256 포함), safety512, thinking=false를 적용한다. 정확한 tokenizer를 제공하지 않는 로컬 모델에는 UTF-8바이트+메시지 framing의 보수 추정기를 사용하고 정확한 토큰 수로 표현하지 않는다. 실제 Ollama prompt_eval_count와 비교하여 과소 추정·상한 초과는 결과 수락 전에 실패시킨다. 다른 모델/컨텍스트는 검증 없이 자동 활성화하지 않는다.

현재 질문과 고정 system 규칙부터 예산을 확보한다. 단독 입력도 불가능하면413, 비동기 실행 중 발견한 초과는 명시 CONTEXT_LIMIT 오류로 종료한다. 현재 질문/문답 쌍을 중간에서 자르지 않는다. 저장 window는 최대10개 메시지, 모델 입력은 현재 질문을 포함해10개 이하가 되도록 이전 완전한 문답을 줄인다. 도구 메시지는 아직 지원하지 않으므로 불완전한 tool pair를 임의로 수락하지 않는다.

## Rolling Summary

기본 압축 기준은 보수 추정4,000이며 실제 입력 예산 초과/10개 window 초과 시 더 일찍 압축한다. 요약은 초기 추출형(extractive-v1)으로 목표·명시 정정·미해결 질문·개념 문장을 출처와 함께 보존한다. 모델이 새로운 사실을 창작하는 요약은 사용하지 않는다. 이전 summary의 lineage와 revision, 새로 덮은 source 범위·hash를 기록하고 window와 중복 주입하지 않는다. 보관 예산을 넘으면 낮은 우선순위의 오래된 인용부터 제외하며 중요 목표·정정·미해결 질문을 우선한다. 품질 검증 실패 시 제한된 최근 window로 예산을 맞추거나 명시 실패한다.

summary는 인용 데이터이며 system 지침으로 삽입하지 않는다. 학생의 목표/정정/미해결 인용을 AI의 추론으로 덮어쓰지 않는다. 새 질문의 명시 정정(`정정:`/`정정합니다`)은 등록 트랜잭션에서 세대/fence·head·기존 작업/예약을 무효화한다. 이후 답변이 실패/취소되어도 이전 요약을 복구하지 않는다. 새 요약 후보는 답변 수락 때만 게시한다. 일반 자연어의 모든 모순을 자동 판정한다고 주장하지 않는다. 예산상 prompt의 요약 인용 일부를 제외할 수 있으나 승인 state의 출처 있는 summary는 유지한다.

## 게시·무효화

압축 후보는 checkpoint와 함께 격리한다. 답변 수락 트랜잭션에서만 압축 이벤트·장기 추출 예약 메타데이터를 기록한다. 추출은 RESERVED 상태이며8단계의 실제 추출/게시 완료를 의미하지 않는다. 원본 메시지는 압축으로 삭제하지 않는다.6단계 legacy head는 승인된 작은 window만 변환하고 checkpoint lineage로 표시한다.

본인 `DELETE /ai/sessions/{id}/context`는 세대/fence를 증가시키고 모든 비종료 작업을 취소·head를 폐기하며 기존 이벤트/추출 예약을 무효화한다. 상담 원본과 session은 유지한다. 세션 삭제/탈퇴도 같은 무효화 경로를 사용한다. stale summary·checkpoint·예약이 재생성되지 않도록 동일 사용자→session→job 잠금과 현재 세대를 검증한다.8단계 기억 수정/삭제는 이 hook에 연결한다.

## 완료 게이트

한국어/UTF-8·4,000 경계·작은 context/초장문·최근10개/문답 쌍·요약 실패·명시 정정·목표/미해결 보존·출처/revision·중복 압축/예약·삭제/reset 경합·실제 Ollama usage를 검증한다. 기존 기억/비동기/인증/일반 채팅 필수 CI를 통과한 뒤 develop 병합·Jira 완료 처리한다.

근거: [Ollama chat request/usage](https://github.com/ollama/ollama/blob/main/api/types.go), [기존 Context 정책](CONTEXT_ENGINEERING.md).
