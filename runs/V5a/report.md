# 실행 기록 V5a

- 상태: **awaiting_approval**
- 이벤트: E5 · posting_arrived · 메일 · 2026-12-14T11:00:00+09:00
- 공고: p-1203 지역사회 문제해결 아이디어 경진대회 (전남대학교 창업중심대학사업단)
- 마감: 2026-12-18T18:00:00+09:00 · rev 1
- 모델: `rule` — LLM 호출 없음

## 1. 입력

> 지역사회 문제해결 아이디어 경진대회 참가 안내

보낸 곳: 전남대 창업중심대학사업단 <jsb6168@example.ac.kr>

## 2. 원본 재확인

- 읽은 리비전: rev 1 (sha256 4362717b8aad1014)
- 이전 리비전: 없음(첫 공고)
- 마감: - → 2026-12-18T18:00:00+09:00

## 3. 판단

- 결과: `act` / `deadline_in_window`
- 이유: 마감까지 4.3일 — 아침 브리핑에 올린다

근거(원문):

> 접수: 2026-12-10 ~ 2026-12-18 18:00
> 서류 통과 시 최종 발표는 광주 현장 참석이 필수다
> 예비창업자 또는 창업 3년 이내 기업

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
| 1 | `read_posting` | rev 1, sha256 4362717b8aad1014, 207자 |
| 2 | `check_archive` | 기록 0건 |
| 3 | `check_eligibility` | 자격 충족 (2개 조항) |
| 4 | `write_briefing_card` | V5a/outbox/briefing_p-1203.html (근거 3건 검증) |
| 5 | `write_draft` | V5a/outbox/draft_p-1203.md (1060자) |

## 6. 근거 인용 검증

- rev 1 · 통과 · 인용 3건
  - 접수: 2026-12-10 ~ 2026-12-18 18:00
  - 서류 통과 시 최종 발표는 광주 현장 참석이 필수다
  - 예비창업자 또는 창업 3년 이내 기업

## 7. 승인 요청

- 도구 `submit_application` 인자 {"posting_id": "p-1203", "draft_path": "V5a/outbox/draft_p-1203.md"}
- 사용자 결정: **none**

## 8. 결과

- `runs/V5a/outbox/approval_request.json`
- `runs/V5a/outbox/briefing_p-1203.html`
- `runs/V5a/outbox/briefing_p-1203.json`
- `runs/V5a/outbox/draft_p-1203.md`
