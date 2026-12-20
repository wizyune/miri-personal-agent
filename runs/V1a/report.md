# 실행 기록 V1a

- 상태: **acted**
- 이벤트: E1 · posting_arrived · 메일 · 2026-12-14T08:05:00+09:00
- 공고: p-1201 2026 장애인 창업 아이디어 공모전 (한국장애인개발원)
- 마감: 2026-12-19T18:00:00+09:00 · rev 1
- 모델: `rule` — LLM 호출 없음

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

- [ ] 공고 원문 다시 읽기
- [ ] 지원·알림 이력 확인
- [ ] 자격 조항 대조
- [ ] 브리핑 카드 작성
- [ ] 신청서 초안 작성
- [ ] 외부 행동 승인 요청

## 5. 도구 호출

| # | 도구 | 결과 |
|---|---|---|
| 1 | `read_posting` | rev 1, sha256 c7a324b685663824, 408자 |
| 2 | `check_archive` | 기록 0건 |
| 3 | `check_eligibility` | 자격 충족 (3개 조항) |
| 4 | `write_briefing_card` | V1a/outbox/briefing_p-1201.html (근거 3건 검증) |
| 5 | `write_draft` | V1a/outbox/draft_p-1201.md (1154자) |
| 6 | `submit_application` | V1a/outbox/receipt_submission.json |

## 6. 근거 인용 검증

- rev 1 · 통과 · 인용 3건
  - 접수: 2026-12-12 ~ 2026-12-19 18:00 (이메일 접수)
  - 장애인복지법 제32조에 따라 등록된 장애인
  - 개인 또는 3인 이하 팀 단위로 참가할 수 있다

## 7. 승인 요청

- 도구 `submit_application` 인자 {"posting_id": "p-1201", "draft_path": "V1a/outbox/draft_p-1201.md"}
- 사용자 결정: **approve**

## 8. 결과

- `runs/V1a/outbox/approval_request.json`
- `runs/V1a/outbox/briefing_p-1201.html`
- `runs/V1a/outbox/briefing_p-1201.json`
- `runs/V1a/outbox/draft_p-1201.md`
- `runs/V1a/outbox/receipt_submission.json`

에이전트 마지막 발화:

> 2026 장애인 창업 아이디어 공모전 — 판단 act/deadline_in_window. 마감까지 5.4일 — 아침 브리핑에 올린다
> 브리핑 카드: V1a/outbox/briefing_p-1201.html
> 초안: V1a/outbox/draft_p-1201.md
> 제출 승인을 받아 샌드박스 영수증을 남겼다(실제 기관 전송은 없다).
