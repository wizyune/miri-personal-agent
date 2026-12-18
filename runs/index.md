# 실행 기록 모음

## 핵심 기록 — 제출용 5건 (R5는 프로필 2종으로 두 번)

| 기록 | 이벤트 | 모델 | 상태 | 판단 | 결과물 |
|---|---|---|---|---|---|
| [R1](R1/report.md) | E1 | `rule` | acted | act/deadline_in_window | 5개 |
| [R2](R2/report.md) | E2 | `rule` | silent | silent/duplicate | 0개 |
| [R3](R3/report.md) | E3 | `rule` | silent | silent/already_submitted | 0개 |
| [R4](R4/report.md) | E4 | `rule` | rejected | act/urgent_deadline | 4개 |
| [R5a](R5a/report.md) | E5 | `rule` | awaiting_approval | act/deadline_in_window | 4개 |
| [R5b](R5b/report.md) | E5 | `rule` | silent | silent/ineligible | 0개 |

## 실 LLM 실행 기록 (L*) — OpenAI Responses API 스트리밍

| 기록 | 이벤트 | 모델 | 상태 | 판단 | 결과물 |
|---|---|---|---|---|---|
| [L1](L1/report.md) | E1 | `responses:gpt-6.1-sol` | awaiting_approval | act/deadline_in_window | 4개 |
| [L2](L2/report.md) | E1 | `responses:gpt-6.1-sol` | acted | act/deadline_in_window | 5개 |
| [L3](L3/report.md) | E4 | `responses:gpt-6.1-sol` | rejected | act/urgent_deadline | 4개 |
| [L4](L4/report.md) | E2 | `responses:gpt-6.1-sol` | silent | silent/duplicate | 0개 |

## 영상 촬영용 재실행 (V*) — 데모 영상에 나온 그대로의 실행

| 기록 | 이벤트 | 모델 | 상태 | 판단 | 결과물 |
|---|---|---|---|---|---|
| [V1](V1/report.md) | E1 | `rule` | awaiting_approval | act/deadline_in_window | 4개 |
| [V1a](V1a/report.md) | E1 | `rule` | acted | act/deadline_in_window | 5개 |
| [V2](V2/report.md) | E2 | `rule` | silent | silent/duplicate | 0개 |
| [V3](V3/report.md) | E3 | `rule` | silent | silent/already_submitted | 0개 |
| [V4](V4/report.md) | E4 | `rule` | rejected | act/urgent_deadline | 4개 |
| [V5a](V5a/report.md) | E5 | `rule` | awaiting_approval | act/deadline_in_window | 4개 |
| [V5b](V5b/report.md) | E5 | `rule` | silent | silent/ineligible | 0개 |
