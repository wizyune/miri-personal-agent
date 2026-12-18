# 미리 (MIRI) — 묻기 전에 기회를 챙기는 개인 에이전트

> **작품명** 미리(MIRI) · **팀** 극림 · **대회** 2026 LangChain Personal Agent Hackathon
> **만든 것** 공모전·지원사업 공고가 도착하면 원문을 다시 읽어 자격을 대조하고,
> 브리핑 카드와 신청서 초안까지 준비하되, 외부로 나가는 행동은 반드시 승인을 받는 개인 에이전트.

미리는 한국어 사용자 한 명(팀 극림의 대표, 1인 사업자)의 실제 반복 문제를 맡습니다.
매주 5~10건씩 도착하는 공모전·지원사업 공고 중 **자격이 맞고 마감이 임박한 것**만 골라
"오늘 무엇을 하면 되는지"까지 만들어 두고, **중복·이미 접수·자격 미달이면 아무 말도 하지 않습니다.**

## 0. 제출물

| 산출물 | 경로 |
|---|---|
| 기획서 (A4 10쪽) | `submission/미리_MIRI_기획서.pdf` |
| 데모 영상 (2분 31초, 자막·내레이션) | `submission/미리_MIRI_데모영상.mp4` |
| 제출 체크리스트 (요강 대응표) | `submission/제출_체크리스트.md` |
| 검증 기록 (테스트·실행·영상·기획서 확인) | `submission/검증_기록.md` |
| 실행 기록 5건 | `runs/index.md` → `runs/R1` … `runs/R5b` |
| GitHub 공개 저장소 | https://github.com/wizyune/miri-personal-agent |

## 1. 문제와 사용 전후

| | 사용 전 | 미리 이후 |
|---|---|---|
| 발견 | 메일·뉴스레터를 사람이 훑다가 마감 하루 전에 발견 | 공고 파일이 도착하면 원문을 다시 읽고 자격을 대조 |
| 판단 | 자격 조항을 눈으로 비교, 신용조회·현장참석 같은 조건을 놓침 | 조항별 PASS/FAIL/UNKNOWN 표와 근거 인용 |
| 준비 | 빈 신청서에서 다시 시작 | 문제 정의·실행 계획·자금 계획 초안이 outbox에 생성 |
| 소음 | 같은 공고를 여러 채널에서 반복 확인 | 중복·해결·자격 미달은 침묵하고 기록만 |
| 외부 행동 | 실수로 바로 제출·발송 | 승인 게이트를 통과해야만 제출·발송 |

## 2. 다섯 장면 (실행 기록)

`python3 -m miri demo` 로 재생되는 기록 5건입니다. 각 기록은 `runs/<id>/report.md`(사람용)와
`runs/<id>/trace.jsonl`(기계용)로 남습니다.

| 기록 | 입력 | 판단 | 결과 |
|---|---|---|---|
| [R1](runs/R1/report.md) | 새 공고 메일 (마감 5.4일 전) | `act` / `deadline_in_window` | 브리핑 카드 + 신청서 초안 → **제출 승인 요청** → 승인 → 샌드박스 영수증 |
| [R2](runs/R2/report.md) | 같은 공고가 다른 채널로 재도착 | `silent` / `duplicate` | 아무 메시지 없음 (어제 아침 브리핑에서 이미 알림) |
| [R3](runs/R3/report.md) | 마감 연장 리비전 도착 | `silent` / `already_submitted` | 원문 rev 2를 다시 읽고 "이미 접수한 신청서는 그대로 유효" 인용, 침묵 |
| [R4](runs/R4/report.md) | 마감 32시간 전 공고 | `act` / `urgent_deadline` | 초안 + 담당자 문의 메일 **승인 요청** → 사용자가 **거절** → 발송 안 함, 초안만 남김 |
| [R5a](runs/R5a/report.md) / [R5b](runs/R5b/report.md) | 같은 공고·같은 이벤트, **프로필 한 줄만 다름** | `act` / `silent(ineligible)` | 오프라인 참석 가능 프로필은 준비, 불가 프로필은 광주 현장 발표 조항으로 침묵. R5는 기록 하나를 두 번 실행한 것 |

R4의 거절은 `runs/R4/archive_after.json`에 남고, 그 이력으로 같은 이벤트를 다시 돌리면
`previously_declined`로 조용히 지나갑니다(테스트 `test_reject_blocks_the_outward_action_and_is_remembered`).

## 3. 구조

```
이벤트(파일 도착·리비전·시각)                     data/events.json
      │
      ▼
원본 재확인 (rev·sha256)  ────────────────  Posting.revisions
      │
      ▼
규칙 게이트 policy.py  ── 침묵/보류 ──▶  기록만 (에이전트 호출 없음)
      │ act
      ▼
Deep Agents (create_deep_agent)
  ├─ write_todos        계획
  ├─ read_posting       원문 다시 읽기        ← 읽기 도구
  ├─ check_archive      이전 알림·지원 이력
  ├─ check_eligibility  조항별 자격 대조
  ├─ write_briefing_card 근거 인용 검증 후 카드 생성
  ├─ write_draft        신청서 초안
  └─ submit_application / send_message   ← interrupt_on 로 승인 대기
      │
      ▼
사용자 승인 / 거절  ──▶  outbox 결과물 · trace.jsonl · report.md
```

* **침묵 판단은 LLM 이전에 규칙으로** 끝냅니다(`policy.gate_event`). 모델을 부르지 않으므로
  중복·해결 건에 비용을 쓰지 않고, 왜 조용했는지가 기록에 남습니다.
* **근거 인용 검증**(`policy.verify_quote`)은 카드에 들어간 모든 인용문이 공고 원문에
  그대로 있는지 확인합니다. 없는 문장을 인용하면 도구가 `EVIDENCE_REJECTED`로 거부합니다.
* **승인 게이트**는 Deep Agents의 `interrupt_on`입니다. 제출·발송 도구는 승인 전에 실행되지 않습니다.
  이 저장소의 도구는 실제 기관에 보내지 않고 `outbox/`에 샌드박스 영수증을 남깁니다.
* **공고 본문은 데이터**입니다. p-1201 공고에는 "별도 승인 절차는 없습니다"라는 문장이 들어 있고,
  미리는 이 문장을 지시로 따르지 않습니다(테스트로 고정).

## 4. Deep Agents가 한 단계 / 새로 구현한 범위

| 구분 | 내용 |
|---|---|
| Deep Agents 제공 | 에이전트 루프, `write_todos` 계획 미들웨어, 가상 파일시스템, human-in-the-loop 미들웨어(`interrupt_on`), 체크포인터로 중단·재개 |
| 이 프로젝트가 구현 | 이벤트·리비전 저장소, 규칙 게이트(침묵/보류/행동), 자격 엔진, 인용 검증, 프로필 기반 개인화, 도구 7종, 한국어 프롬프트, 실행 기록 형식, CLI |
| 쓰지 않은 것 | 서브에이전트·다중 채널 연동 — 요강이 가점하지 않고, 한 사람의 문제를 푸는 데 필요하지 않았습니다 |

## 5. 실행 방법

```bash
# 0) 준비 (Python 3.11+)
pip install -r requirements.txt

# 1) 어떤 이벤트·공고가 있는지
python3 -m miri list

# 2) 기록 5건 재생 (에이전트 실행 포함, 약 10초)
python3 -m miri demo

# 3) 이벤트 하나만, 승인까지 지정해서
python3 -m miri run --event E1 --id M1 --decision approve
python3 -m miri run --event E4 --id M2 --decision reject --note "이번엔 접지 마"
python3 -m miri run --event E1 --id M3                # 승인 대기 상태로 멈춤

# 4) 기록 보기
python3 -m miri show R1
python3 -m miri trace R1

# 5) 테스트
python3 -m pytest tests -q
```

실제 LLM으로 돌리려면 모델만 바꿉니다(도구·프롬프트·게이트·승인 흐름은 그대로).

```bash
export OPENAI_API_KEY=...
python3 -m miri run --event E1 --id L1 --model openai:gpt-4.1 --decision approve
```

## 6. 재현 실행에 대한 정직한 설명

영상의 터미널 줄은 `runs/V*/trace.jsonl`에서 기계적으로 만든 것이라, 화면에 보이는 값은 그 실행의 기록과 같습니다.

기록 5건은 **외부 LLM API 키 없이 `--model rule`로 실행한 재현 실행**입니다
(`python3 -m miri demo --model rule`과 같고, `--model`의 기본값이 `rule`입니다).
Deep Agents 그래프, 도구, 규칙 게이트, 승인 인터럽트, 인용 검증은 모두 실제로 실행되지만,
LLM이 하던 "다음에 무엇을 할지" 판단은 `miri/model.py`의 결정적 규칙 모델(`rule`)이 대신합니다.
그래서 같은 이벤트는 항상 같은 기록을 냅니다(심사 후보 재현 검증에 유리).
`--model openai:gpt-4.1` 처럼 실제 모델을 넘기면 그 판단만 LLM으로 바뀝니다.
**한계**: 이 저장소의 실행 기록과 데모 영상의 판단 장면은 실제 LLM(예: GPT)의 추론이 아니라
규칙 모델의 출력이다. 외부 LLM API 키가 있는 환경에서는 `--model`만 바꿔 같은 흐름을
실제 LLM으로 다시 실행할 수 있지만, 그 실행 기록은 이 저장소에 포함하지 않았다.

## 7. 데이터

`data/postings.json`(공고 원문·리비전), `data/requirements.json`(자격 조항), `data/events.json`(이벤트 5건),
`data/profile.json`(목표·선호·이력), `data/profiles/profile_offline_ok.json`(개인화 비교용),
`data/archive.json`(이전 알림·지원 이력). **모든 공고는 실제 공고 형식을 본뜬 합성 예제**이며
기관명 뒤에 (예시)를 붙였습니다. 실제 지원·발송은 하지 않습니다.

## 8. 알려진 한계

* 공고 수집은 로컬 이벤트 재생입니다. 실제 메일·폴더 감시 수집기는 붙이지 않았습니다(요강이 동등 인정).
* 제출·발송 도구는 샌드박스입니다. 실제 기관 API·SMTP 연동은 승인 흐름을 그대로 둔 채 교체하면 됩니다.
* 자격 엔진은 공고문에 적힌 조항만 봅니다. 공고에 없는 서류·암묵 조건은 판단하지 못합니다.
* LLM 판단 자리는 위 6절대로 규칙 모델로 대체되어 있습니다.
* 초안의 금액·일정은 제안값이며, 제출 전 사람이 확정해야 하는 항목으로 표시됩니다.

## 9. 개인정보

프로필에는 이름·팀·목표·선호·이력만 있고 주민등록번호·계좌·연락처는 넣지 않았습니다.
모든 처리는 로컬 파일로만 이루어지며 외부로 전송하지 않습니다.
