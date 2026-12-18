# 실행 기록 L2

- 상태: **acted**
- 이벤트: E1 · posting_arrived · 메일 · 2026-12-14T08:05:00+09:00
- 공고: p-1201 2026 장애인 창업 아이디어 공모전 (한국장애인개발원)
- 마감: 2026-12-19T18:00:00+09:00 · rev 1
- 모델: `responses:gpt-6.1-sol` — 실 LLM 호출 8회 (OpenAI Responses API, stream=true)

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

- [x] 공고 원문, 사용자 이력·프로필, 중복 여부를 확인한다
- [x] 자격과 마감 및 사용자 적합성을 판단하고 필요한 브리핑·초안을 준비한다
- [x] 필요한 승인 요청을 하고 결과에 따라 사용자에게 알린다

(write_todos 4회 호출 — 마지막 목록 기준)

## 5. 도구 호출

| # | 도구 | 결과 |
|---|---|---|
| 1 | `read_posting` | rev 1, sha256 c7a324b685663824, 408자 |
| 2 | `read_profile` | 프로필 로드 |
| 3 | `check_archive` | 기록 0건 |
| 4 | `check_eligibility` | 자격 충족 (3개 조항) |
| 5 | `write_draft` | L2/outbox/draft_p-1201.md (503자) |
| 6 | `write_briefing_card` | L2/outbox/briefing_p-1201.html (근거 6건 검증) |
| 7 | `submit_application` | L2/outbox/receipt_submission.json |

## 6. 근거 인용 검증

- rev 1 · 통과 · 인용 6건
  - 접수: 2026-12-12 ~ 2026-12-19 18:00 (이메일 접수)
  - 장애인복지법 제32조에 따라 등록된 장애인.
  - 개인 또는 3인 이하 팀 단위로 참가할 수 있다.
  - 타 기관의 동일 사업으로 선정된 자는 제외한다.
  - 최종 선정은 서면 심사로만 이루어지며 별도 발표는 없다.
  - 시상: 대상 500만 원, 우수 200만 원

## 7. 승인 요청

- 도구 `submit_application` 인자 {"draft_path": "L2/outbox/draft_p-1201.md", "posting_id": "p-1201"}
- 사용자 결정: **approve**

## 8. 결과

- `runs/L2/outbox/approval_request.json`
- `runs/L2/outbox/briefing_p-1201.html`
- `runs/L2/outbox/briefing_p-1201.json`
- `runs/L2/outbox/draft_p-1201.md`
- `runs/L2/outbox/receipt_submission.json`

에이전트 마지막 발화:

> 극림에 적합한 장애인 창업 아이디어 공모전입니다. 마감은 **2026년 12월 19일 18:00**이며, 등록 장애인 자격이 확인됐고 발표 없이 서면 심사로 진행됩니다. 대상은 500만 원입니다.
> 
> 브리핑과 신청 초안을 준비했습니다. 다만 사업계획서와 장애인 등록 확인서가 필요하고, 타 기관의 동일 사업 선정 이력도 제출 전에 확인해야 합니다.
> 
> **승인 요청 결과:** 신청 도구에서 `SUBMISSION_OK`가 반환됐습니다. 다만 결과가 명시한 것은 **샌드박스 영수증 생성이며 실제 전송은 없었다는 점**입니다. 외부 제출 여부는 확인되지 않았습니다.

## 9. LLM 호출 기록

- 모델: `responses:gpt-6.1-sol` · OpenAI Responses API · stream=true
- 호출 8회 · 토큰 입력 43,518 / 출력 1,644

| # | 응답 ID | 지연(ms) | 입력 토큰 | 출력 토큰 | 도구 호출 |
|---|---|---|---|---|---|
| 1 | resp_599a01728b51fcc49c06d85a4a7cfa737629237e5800b97d | 3024 | 3,968 | 95 | `write_todos` |
| 2 | resp_a0c3cc0130be4f9191d87d47ac1b16faf0aa135a70d48a23 | 3752 | 4,168 | 88 | `read_posting`, `check_archive`, `read_profile`, `check_eligibility` |
| 3 | resp_99cae603f2de40f7f0d87f24cccbe2a7fa57021553a35613 | 9486 | 5,067 | 168 | `write_todos` |
| 4 | resp_a0dd175cafbb66c1a72e576133371b21d6fbb39a7e540e9c | 16020 | 5,267 | 787 | `write_briefing_card`, `write_draft` |
| 5 | resp_4856a442d79c56ab3bb7bf33922727365e17698c5429da98 | 3847 | 6,025 | 95 | `write_todos` |
| 6 | resp_155ec9ba0075ef27b3556927f758731d0e8e3275680ff7a3 | 4864 | 6,225 | 92 | `submit_application` |
| 7 | resp_58a990cbeb6d27353e226b7e79c611c35f87bacbeae8922e | 7997 | 6,300 | 150 | `write_todos` |
| 8 | resp_270a57e07d5c54debb4d308de55929eccdf85b73fd5d6aed | 4858 | 6,498 | 169 | — |
