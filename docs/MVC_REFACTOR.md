# TUT-105 MVC 1차 구조 개선

2026-12-04 사용자 요청으로 보안/부하 후속 검증보다 MVC 구조 개선을 우선한다. Java21·React/TypeScript·Spring MVC REST·기존9서비스를 유지한다. [Spring MVC 응답 처리](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responsebody.html)에 따라 React가 JSON 응답으로 화면을 구성한다.

## 역할과 의존성

| 역할 | 책임 | 위치 |
| --- | --- | --- |
| View | 사용자 입력·상태와 화면 표시 | frontend/src React 컴포넌트 |
| Controller | HTTP/WS 입력 검증·인증 주체 전달·응답 코드 | 기능별 web/socket |
| Model / Service | 권한·유스케이스·트랜잭션·잠금·일관성 | 기능별 service/entity |
| Model / Repository | SQL/JPA·영속화 | 기능별 repository |
| DTO | HTTP 요청·응답의 명시적 전송 계약 | 기능별 dto |

Controller는 Repository/JDBC/Entity에 직접 의존하지 않고 Service를 호출한다. DTO는 Controller/Service 구현에 의존하지 않는다. Service의 내부 작업 상태·잠금 결과는 외부 DTO와 구분한다. 공통 ApiException/PageResult의 기존 common.web 위치는 이번에 이동하지 않는다.

## 1차 범위와 계약

- ChatService.MessagePage·AiService.History·PresenceService.Status를 기능별 DTO로 이동한다. JSON 필드/널 cursor/배열/순서·생성 시점은 그대로 유지한다.
- 일반 메시지 송신도 Service에서 MessageView로 반환해 Controller가 Entity 변환에 관여하지 않게 한다. 기존 send 트랜잭션과 저장/멱등 경로를 유지한다. 학습 분석 화면의 전송 타입은 frontend/src/models/learning.ts로 분리하고 View 로직은 유지한다.
- learning overview와 공개 graph catalog/observations의 Object/Map 응답을 명시적 record DTO로 정의한다. Repository의 행을 Service에서 DTO로 변환하고 DB 행/추가 컬럼이 그대로 노출되지 않게 한다. 집계 count는 long, confidence는 double, UUID/날짜는 기존 JSON 문자열 형식을 유지한다.
- Controller의 학생 주체, Graph/Overview Service의 현재 권한 확인·트랜잭션/호출 순서, 일반/AI 모듈 분리·Outbox/lease/fence/취소·삭제 정책을 바꾸지 않는다. URL·query 거절·HTTP 상태·SQL·DDL·보안 설정은 유지한다.
- React는 기존 API를 소비하는 View로 유지한다. JSP/Thymeleaf 전환·전면 폴더 이동·내부 worker Map 프로토콜·프런트엔드 전체 리팩터링은 이번에 포함하지 않는다.

## 검증과 리뷰

필드·생성자·공개 메서드의 타입 의존성을 검사해 Controller의 Repository/Entity 의존 및 DTO의 상위 계층 의존을 거절한다. 이번 범위 응답은 Object/Map/Service 내부 타입으로 돌아가지 못하게 검증한다. 고정 JSON 계약으로 정상·빈 배열·null cursor·큰 집계 값과 그래프/학습 분석의 정확한 필드·중첩 형식을 검사한다. JDBC Row Map의 내부 필드는 응답에 추가되지 않아야 한다. 새 의존성은 추가하지 않는다.

Java21 strict build·실제 인증/일반 채팅/AI/Graph·분석/UI 회귀 및 최신 head 필수 Linux CI로 확인한다. 가상 데이터/모델 프로토콜 fixture만 사용한다. 원본 볼륨·모델·비밀값을 초기화하지 않는다. 보안 잔여481건과 AI 부하/백업 검증은 별도 미완료로 추적한다.

## 브랜치와 선행 변경

실제 Jira [TUT-105](https://gad03302.atlassian.net/browse/TUT-105), feature/TUT-105-mvc-structure에서 작업한다. 시작점은 선행 초안 PR13의986fdcc다. develop45aec11 대비 새 PR에는 선행 미병합 변경도 포함되므로 MVC 고유 diff는986fdcc 이후이며 리뷰에 명시한다. PR base는 develop, 선행 보안 차단이 남아 있으므로 초안을 유지하고 완료/병합하지 않는다.

## 1차 구현·로컬 검증 기록

ChatDtos.MessagePage/AiDtos.History/common.dto.PresenceStatus, GraphDtos와 LearningDtos를 추가·정리했다. 일반 송신의 Entity→MessageView 변환은 기존 @Transactional send 안으로 옮겼고 WS도 같은 유스케이스를 재사용한다. Graph/Overview의 권한 검사·Repository 호출 순서는 유지하면서 공개 필드만 명시 매핑한다. React 학습 분석 모델 타입은 models/learning.ts에 분리했다. SQL/DDL·의존성/lock·URL·보안 설정은 변경하지 않았다.

Java21 strict Gradle build 성공, JUnit25개(기존17+신규8) 실패0/skip0, React strict 타입 검사(앱/설정/시험 포함)·production build 성공이다. 새8시험은 계층 선언2·JSON 계약2·서비스 매핑/인가4다. 최초 샌드박스 Gradle 실행은 C:\.gradle 잠금 디렉터리 권한으로 실패했고, 정상 캐시 권한의 재실행에서 컴파일/시험을 통과했다. 해당 환경 실패를 시험 통과로 세지 않는다.

backend/frontend만 기존 볼륨/비밀값으로 재빌드·교체했고 환경/인증 검증을 통과한 후 일반 채팅/AI/Graph/분석·UI를 순차 검증한다. 최종 실행별 결과와 최신 head 필수 Linux CI는 TUT-105/초안 PR에 추가 기록한다. 전체 회귀/CI가 끝나기 전 통과로 기록하지 않는다. 실제 모델 부하·AI 내부/기억/RAG 전체 DTO 정리는 후속 범위다.

보안481개는986fdcc의 이전 이미지 검사에서 남았던 항목 수다. 이번 MVC 이미지로 기존 공급자 판정을 자동 승계하지 않으며 새 전체 SBOM/판정은 이번에 실행하지 않는다. TUT-99/AI 부하/백업 복원은 계속 미완료다.
