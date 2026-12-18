# 실행 기록 L1

- 상태: **awaiting_approval**
- 이벤트: E1 · posting_arrived · 메일 · 2026-12-14T08:05:00+09:00
- 공고: p-1201 2026 장애인 창업 아이디어 공모전 (한국장애인개발원)
- 마감: 2026-12-19T18:00:00+09:00 · rev 1
- 모델: `responses:gpt-6.1-sol` — 실 LLM 호출 6회 (OpenAI Responses API, stream=true)

## 1. 입력

> [한국장애인개발원] 2026 장애인 창업 아이디어 공모전 안내

보낸 곳: 장애인개발원 공지 구독 <notice@example.org>

## 2. 원본 재확인

- 읽은 리비전: rev 1 (sha256 c7a324b685663824)
- 이전 리비전: 없음(첫 공고)
- 마감: - → 2026-12-19T18:00:00+09:00

## 3. 판단

- 결과: `act` / `deadline_in_window`
- 이유: 마감까지 5.4일 — 아침 브리핑에 올린다

근거(원문):

> 접수: 2026-12-12 ~ 2026-12-19 18:00 (이메일 접수)
> 장애인복지법 제32조에 따라 등록된 장애인
> 개인 또는 3인 이하 팀 단위로 참가할 수 있다

## 4. Deep Agents가 세운 계획

- [x] 공고 원문과 프로필·이력·자격을 확인한다
- [x] 말할 가치가 있으면 브리핑 카드와 신청서 초안을 준비한다
- [ ] 준비가 끝나면 승인 요청을 보내고 결과를 알린다

(write_todos 3회 호출 — 마지막 목록 기준)

## 5. 도구 호출

| # | 도구 | 결과 |
|---|---|---|
| 1 | `read_posting` | rev 1, sha256 c7a324b685663824, 408자 |
| 2 | `read_profile` | 프로필 로드 |
| 3 | `check_eligibility` | 자격 충족 (3개 조항) |
| 4 | `check_archive` | 기록 0건 |
| 5 | `write_draft` | L1/outbox/draft_p-1201.md (716자) |
| 6 | `write_briefing_card` | L1/outbox/briefing_p-1201.html (근거 8건 검증) |

## 6. 근거 인용 검증

- rev 1 · 통과 · 인용 8건
  - 접수: 2026-12-12 ~ 2026-12-19 18:00 (이메일 접수)
  - 장애인복지법 제32조에 따라 등록된 장애인.
  - 개인 또는 3인 이하 팀 단위로 참가할 수 있다.
  - 타 기관의 동일 사업으로 선정된 자는 제외한다.
  - 사업계획서 5쪽 이내 (문제 정의, 해결 방식, 실행 계획, 자금 사용 계획)
  - 장애인 등록 확인서
  - 최종 선정은 서면 심사로만 이루어지며 별도 발표는 없다.
  - 시상: 대상 500만 원, 우수 200만 원

## 7. 승인 요청

- 도구 `submit_application` 인자 {"draft_path": "L1/outbox/draft_p-1201.md", "posting_id": "p-1201"}
- 사용자 결정: **대기**

## 8. 결과

- `runs/L1/outbox/approval_request.json`
- `runs/L1/outbox/briefing_p-1201.html`
- `runs/L1/outbox/briefing_p-1201.json`
- `runs/L1/outbox/draft_p-1201.md`

## 9. LLM 호출 기록

- 모델: `responses:gpt-6.1-sol` · OpenAI Responses API · stream=true
- 호출 6회 · 토큰 입력 30,922 / 출력 1,410

| # | 응답 ID | 지연(ms) | 입력 토큰 | 출력 토큰 | 도구 호출 |
|---|---|---|---|---|---|
| 1 | resp_3e85d5969d71bcdf7f55d89146d536964887ad6b657eb481 | 4291 | 3,968 | 90 | `write_todos` |
| 2 | resp_3a2359b02b393ec71913b482941277acea0bc8081cc544ab | 3386 | 4,158 | 88 | `read_posting`, `read_profile`, `check_archive`, `check_eligibility` |
| 3 | resp_f80c8149a9c695937f9d066c2c7bdd1b93670d3173d4ab59 | 8201 | 5,057 | 158 | `write_todos` |
| 4 | resp_855ff3af1967e2a027ba5bb3a51713fecb5b3373cc25cb8b | 17634 | 5,247 | 908 | `write_briefing_card`, `write_draft` |
| 5 | resp_3614ea3c5adc8d4398cac85e1e8440b9d7cd20f7b414ee53 | 2814 | 6,151 | 90 | `write_todos` |
| 6 | resp_6a666ce68504839c1b393ce5c60d1dffa567aa82688add72 | 7177 | 6,341 | 76 | `submit_application` |
