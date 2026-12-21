# 미리 (MIRI) — 묻기 전에 기회를 챙기고, 승인 없이는 대신하지 않는 개인 에이전트

**한국어** | 팀명: **극림**

> **대회 제출작.** 2026 LangChain Personal Agent Hackathon(주최 LangChain KR, 주관 AIFactory)에 제출하는 작품입니다.

| 항목 | 내용 |
|---|---|
| 대회 | [2026 LangChain Personal Agent Hackathon](https://aifactory.space/ko/competitions/9326) |
| 과제 | LangChain Deep Agents로 한 사람의 업무·학습·생활을 돕는 개인 에이전트 구현 |
| 작품명 | 미리(MIRI) |
| 팀명 | 극림 (1인 팀) |
| 구현 내용 | 공모전·지원사업 공고가 도착하면 원문을 다시 읽어 자격을 대조하고, 브리핑 카드와 신청서 초안을 먼저 준비하되 제출·발송은 사용자 승인 뒤에만 실행하는 개인 에이전트 |
| 실행 형태 | Python 3.12 · LangChain Deep Agents 0.7.49 · LangGraph 1.3.3 · 로컬 CLI (외부 전송 없음) |

## 개요

미리는 공모전·지원사업 공고를 반복해서 확인해야 하는 한 사람(팀 극림의 대표)의 실제 문제를 맡는 개인 에이전트입니다.
매주 여러 건씩 메일·뉴스레터·폴더로 도착하는 공고 가운데 **자격이 맞고 마감이 임박한 것**만 골라
"오늘 무엇을 하면 되는지"까지 준비해 두고, **중복·이미 접수·자격 미달·거절한 건이면 아무 말도 하지 않습니다.**

판단은 LangChain Deep Agents가 수행하되, 모델을 부르기 전에 규칙 게이트가 말할지 말지를 먼저 정하고,
카드에 들어가는 인용문은 도구 안에서 원문과 글자 그대로 대조합니다. 제출과 발송 두 도구는
Deep Agents의 human-in-the-loop(`interrupt_on`)에 등록되어 사용자가 승인한 뒤에만 실행됩니다.
이 저장소의 제출·발송 도구는 실제 기관에 보내지 않고 `outbox/`에 샌드박스 영수증과 `.eml`만 남깁니다.

기록은 두 종류입니다. **R1~R5b와 V\***는 API 키 없이 재현되는 결정적 규칙 모델(`--model rule`) 실행이고,
**L1~L4**는 실제 LLM(`responses:gpt-6.1-sol`, OpenAI Responses API `stream=true`) 실행입니다.
두 경우 모두 같은 Deep Agents 그래프, 도구 9종, 규칙 게이트, 인용 검증, 승인 게이트를 거칩니다.

## 제출 자료

| 산출물 | 경로 | 비고 |
|---|---|---|
| 기획서 (A4 10쪽) | `submission/미리_MIRI_기획서.pdf` | 표지 → 개요 → 시스템 구조 → 일반 기능 → 선제적 탐색 → 승인 게이트 → 핵심 시나리오 1·2 → Deep Agents 활용 → 실행 및 검증 기록 |
| 데모 영상 (2분 11초) | `submission/미리_MIRI_데모영상.mp4` | 1280×720, H.264/AAC, 한국어 음성 내레이션(edge-tts)과 문장 자막. 타이틀 → 구조 → 일반 기능 → 먼저 돕는 장면 → 승인을 묻는 장면 → 요약 |
| 영상 자막 (SRT) | `submission/assets/미리_MIRI_데모영상.srt` | 내레이션 문장과 동일한 28개 자막 |
| 소스 ZIP | `submission/미리_MIRI_소스.zip` | 이 작업 폴더의 소스 트리 스냅샷(rev4) |
| 검증 기록 | `submission/검증_기록.md` | 테스트·실행 기록·PDF·영상·개인정보 점검 결과 |
| 제출 체크리스트 | `submission/제출_체크리스트.md` | 요강 요구 대응표와 제출 상태 |
| 실행 기록 | `runs/index.md` | R1~R5b(규칙 모델), L1~L4(실 LLM), V1~V5b(영상 재실행) |
| GitHub 공개 저장소 | https://github.com/wizyune/miri-personal-agent | rev3까지 공개. rev4 반영은 사용자 확인 후 푸시 |

## 서비스 구성

| 구성 요소 | 역할 | 코드 |
|---|---|---|
| 이벤트·공고 저장소 | 로컬 JSON의 이벤트 5건, 공고 6건(리비전 포함), 프로필, 이력 | `data/` · `miri/store.py` |
| 규칙 게이트 | 모델 호출 전에 침묵·보류·행동을 정하고 사유 코드와 원문 근거를 남김 | `miri/policy.py` |
| Deep Agents | 계획(`write_todos`), 읽기·작성 도구, 가상 파일시스템, 메모리·스킬, 승인 인터럽트, 체크포인터 | `miri/agent.py` |
| 도구 9종 | 읽기 5종, 작성 2종, 승인이 필요한 외부 행동 2종 | `miri/tools.py` |
| 메모리·스킬 | 사용자 기준(`/memory/AGENTS.md`)과 작성 규칙 3종(`/skills/*/SKILL.md`) | `miri/workspace/` |
| 승인 게이트 | `submit_application`, `send_message`를 `interrupt_on`으로 멈추고 approve/reject를 기록 | `miri/agent.py` · `miri/runner.py` |
| 기록 | 기계용 `trace.jsonl`, 사람용 `report.md`, 결과물 `outbox/` | `miri/runner.py` |
| 실 LLM 어댑터 | OpenAI Responses API + `stream=true` 스트리밍을 LangChain 메시지로 변환 | `miri/responses.py` |

```
이벤트(메일·뉴스레터·폴더)
   → 원본 재확인(rev·sha256)
   → 규칙 게이트 ── 침묵/보류 ──▶ 기록만 남기고 종료 (LLM 호출 0회)
   → act → Deep Agents
             ├─ write_todos                계획
             ├─ read_posting / list_postings / read_profile / check_archive / check_eligibility
             ├─ write_briefing_card        근거 인용 원문 대조 후 카드 생성
             ├─ write_draft                신청서 초안
             └─ submit_application / send_message   ── interrupt_on: 승인 대기
   → 사용자 approve / reject → outbox · archive_after.json · trace.jsonl · report.md
```

## 일반 기능

| 기능 | 하는 일 | 구현 |
|---|---|---|
| 이벤트 수신·원본 재확인 | 이벤트가 도착하면 공고의 지금 리비전·해시·마감을 다시 읽는다 | `miri/runner.py` · `tools.read_posting` |
| 자격 대조 | 공고 조항을 프로필과 하나씩 비교해 PASS·FAIL·UNKNOWN과 근거를 남긴다 | `policy.check_eligibility` |
| 브리핑 카드 | 마감·자격 통과 수·목표 연결·다음 행동을 한 장의 HTML 카드로 만든다 | `tools.write_briefing_card` |
| 신청서 초안 | 문제 정의·해결 방식·실행 계획·자금 계획·근거·확인 항목 6절 Markdown | `tools.write_draft` |
| 문의 메일 | 공고문에 없는 제출 서류 형식만 담당자에게 묻는 메일을 준비한다 | `tools.send_message` |
| 침묵과 보류 | 중복·이미 접수·거절·자격 미달·조용한 시간에는 말하지 않고 이유만 남긴다 | `policy.gate_event` |
| 개인화 | 목표·선호·이력·메모리를 판단에 넣는다. 프로필 한 줄이 행동을 바꾼다 | `data/profile.json` · `miri/workspace/` |
| 승인 게이트 | 제출·발송을 승인 전에 멈추고 결정을 기록·이력에 남긴다 | `agent.py` · `runner.py` |

도구 9종: `read_posting`, `list_postings`, `read_profile`, `check_archive`, `check_eligibility`(읽기 5),
`write_briefing_card`, `write_draft`(작성 2), `submit_application`, `send_message`(승인 필요 2).

## Deep Agents 활용

| 구분 | 적용 내용 | 코드·파일 |
|---|---|---|
| memory | `/memory/AGENTS.md`에 사용자 기준(목표·선호·제약·승인 원칙)을 두고 `MemoryMiddleware`가 시스템 프롬프트에 항상 로드한다. 실행마다 `agent.invoke({"files": initial_files()})`로 StateBackend에 넣는다. | `miri/workspace/memory/AGENTS.md`, `miri/agent.py` |
| skills | `/skills/` 아래 3종(`write-briefing-card`, `write-application-draft`, `write-inquiry-email`). `SkillsMiddleware`가 이름·설명 목록을 보여 주고 모델이 필요할 때 `read_file`로 전체 규칙을 읽는다. | `miri/workspace/skills/*/SKILL.md` |
| subagents | 사용하지 않는다. 한 이벤트를 한 에이전트가 처리하며, Deep Agents가 자동으로 붙이는 general-purpose 서브에이전트와 `task` 도구는 `HarnessProfile`로 끈다(실 LLM 실행에서 적용). | `agent._disable_general_purpose_subagent` |
| middleware / policy | `TodoListMiddleware`(`write_todos`), `MemoryMiddleware`, `SkillsMiddleware`, `HumanInTheLoopMiddleware`(`interrupt_on`). 그래프 밖의 규칙 게이트(`policy.gate_event`)와 도구 안 인용 검증(`verify_quote`)이 모델 결과를 다시 거른다. | `miri/agent.py`, `miri/policy.py` |
| tools | 읽기 5종, 작성 2종, 승인 필요 2종 | `miri/tools.py` |
| 가상 파일 | StateBackend에 메모리·스킬 파일을 미리 넣고, 에이전트는 `read_file`·`write_todos`로 계획과 규칙을 다룬다. | `agent.initial_files()` |

Deep Agents·LangChain이 제공한 단계는 에이전트 루프, `write_todos` 계획 미들웨어, 가상 파일시스템과 기본 파일 도구,
메모리·스킬 미들웨어, human-in-the-loop 미들웨어와 체크포인터입니다.
이 프로젝트가 새로 구현한 범위는 이벤트·리비전 저장소, 규칙 게이트, 자격 판정 엔진, 도구 9종, 인용 검증,
프로필 기반 개인화, 한국어 프롬프트, 메모리·스킬 내용, 실행 기록 형식, CLI, Responses API 어댑터입니다.

## 처리 절차

1. 이벤트 수신(로컬 JSON: 메일·뉴스레터·폴더 감시)과 원본 재확인(`rev`, `sha256`, 마감 변화)
2. 규칙 게이트: 마감 경과 → 이미 접수 → 이미 거절 → 중복(72시간) → 자격 미달 → 변경 없음/연장만 →
   조용한 시간 → 48시간 이내(즉시) → 7일 이내(아침 브리핑) → 그 밖(보류)
3. 게이트가 `act`일 때만 Deep Agents 실행: `write_todos` → 원문·이력·프로필·자격 확인 → 카드(인용 검증) → 초안
4. 승인 요청 도구(`submit_application` 또는 `send_message`) 호출 시 `interrupt_on`에서 멈춤
5. 사용자 결정: approve면 outbox에 샌드박스 결과물, reject면 외부 영향 없이 초안 유지 + 거절 이력 저장
6. 기록: `trace.jsonl`(기계용), `report.md`(사람용), `result.json`, `outbox/`

## API 키 없이 실행·재현하기

Python 3.11 이상이 필요합니다.

```bash
pip install -r requirements.txt

# 이벤트·공고 목록
python3 -m miri list

# 기록 R1~R5b 재생 (기본 --model rule, 약 10초)
python3 -m miri demo

# 이벤트 하나만 승인/거절을 지정해 실행
python3 -m miri run --event E1 --id M1 --decision approve
python3 -m miri run --event E4 --id M2 --decision reject --note "이번엔 접지 마"
python3 -m miri run --event E1 --id M3             # 승인 대기 상태로 멈춤

# 기록 보기
python3 -m miri show R1
python3 -m miri trace R1

# 테스트
python3 -m pytest tests -q
```

실제 LLM으로 같은 흐름을 돌리려면 모델을 `responses:<model-id>`로 지정합니다. 어댑터가
`$OPENAI_BASE_URL/responses`로 OpenAI Responses API + `stream: true` 요청을 보내고 SSE 스트림을 끝까지 읽어
도구 호출과 텍스트를 LangChain 메시지로 바꿉니다(Chat Completions는 쓰지 않습니다).
API 키는 호출 시점에 `$OPENAI_API_KEY` 환경변수에서만 읽고 기록·리포트·오류 문구에 남기지 않습니다.

```bash
export OPENAI_BASE_URL=https://api.openai.com/v1
read -s OPENAI_API_KEY && export OPENAI_API_KEY
python3 -m miri run --event E1 --id L1 --model responses:gpt-6.1-sol
python3 -m miri run --event E1 --id L2 --model responses:gpt-6.1-sol --decision approve --note "제출 승인 — 그대로 진행"
python3 -m miri run --event E4 --id L3 --model responses:gpt-6.1-sol --decision reject --note "이번엔 접지 마"
python3 -m miri run --event E2 --id L4 --model responses:gpt-6.1-sol
```

## 테스트 실행 결과

```text
$ python3 -m pytest tests -q
................................                                         [100%]
32 passed in 2.09s
```

- `tests/test_policy.py` — 인용 검증, 자격 판정, 게이트 11개 사유 코드
- `tests/test_tools.py` — 원문 읽기, 카드 인용 거부, 초안, 샌드박스 영수증·메일
- `tests/test_agent_flow.py` — 승인·거절·중복·이미 접수·개인화·계획·기록
- `tests/test_workspace.py` — 메모리·스킬 파일, 개인정보 없음, 실행 trace의 workspace 항목

## 실행 기록

`python3 -m miri demo`로 재생되는 R1~R5b는 `--model rule`(기본값)로 실행한 결정적 기록입니다.

| 기록 | 이벤트 | 모델 | 상태 | 판단 | 결과물 |
|---|---|---|---|---|---|
| [R1](runs/R1/report.md) | E1 (마감 5.4일 전) | `rule` | acted | act / deadline_in_window | 5개 |
| [R2](runs/R2/report.md) | E2 (다른 채널, 같은 공고) | `rule` | silent | silent / duplicate | 0개 |
| [R3](runs/R3/report.md) | E3 (rev 1→2 마감 연장) | `rule` | silent | silent / already_submitted | 0개 |
| [R4](runs/R4/report.md) | E4 (마감 32시간 전) | `rule` | rejected | act / urgent_deadline | 4개 |
| [R5a](runs/R5a/report.md) | E5 (오프라인 참석 가능) | `rule` | awaiting_approval | act / deadline_in_window | 4개 |
| [R5b](runs/R5b/report.md) | E5 (기본 프로필) | `rule` | silent | silent / ineligible | 0개 |

실제 LLM(`responses:gpt-6.1-sol`, 2026-12-18) 실행 기록 4건:

| 기록 | 이벤트·결정 | 상태 | LLM 호출 | 입력/출력 토큰 | 결과 |
|---|---|---|---|---|---|
| [L1](runs/L1/report.md) | E1 · 승인 대기 | awaiting_approval | 6회 | 30,922 / 1,410 | 승인 게이트에서 멈춤, 인용 8건 검증 |
| [L2](runs/L2/report.md) | E1 · approve | acted | 8회 | 43,518 / 1,644 | 샌드박스 영수증 생성 |
| [L3](runs/L3/report.md) | E4 · reject | rejected | 10회 | 53,792 / 2,776 | `.eml` 0건, 초안 유지 |
| [L4](runs/L4/report.md) | E2 · 중복 | silent | 0회 | 0 / 0 | 규칙 게이트에서 침묵 |

V1~V5b는 데모 영상에 나온 CLI 실행의 재실행 기록이며, 영상의 터미널 줄은 `runs/V*/trace.jsonl`에서 기계적으로 만들었습니다.

## 재현 실행과 실제 LLM 실행의 구분

- **R1~R5b, V\*** — 외부 LLM API 키 없이 `--model rule`로 실행한 재현 기록입니다. Deep Agents 그래프, 도구 9종,
  메모리·스킬, 규칙 게이트, 승인 인터럽트, 인용 검증, 체크포인터는 모두 실제로 실행되지만,
  "다음에 무엇을 할지"만 `miri/model.py`의 규칙 모델이 대신합니다. 같은 이벤트는 항상 같은 기록을 냅니다.
- **L1~L4** — `--model responses:gpt-6.1-sol`로 OpenAI Responses API(`stream=true`)를 호출해 만든 실제 LLM 기록입니다
  (2026-12-18, `gpt-6.1-sol`). 응답 ID·지연·토큰·도구 호출은 각 `runs/L*/trace.jsonl`의 `kind: llm` 항목에 있습니다.
  L1~L4는 메모리·스킬 파일을 추가하기 전(rev3) 구성으로 실행했고, rev4의 메모리·스킬 연결은 규칙 모델 재현 실행과 테스트로 확인했습니다.
- 데모 영상은 R/V의 규칙 모델 기록을 기준으로 만들었고, 영상 안 터미널에는 "재현 실행 · rule 모델 (API 키 없음)" 배지가 붙습니다.

## 데이터와 개인정보

`data/postings.json`(공고 원문·리비전), `data/requirements.json`(자격 조항), `data/events.json`(이벤트 5건),
`data/profile.json`·`data/profiles/profile_offline_ok.json`(가명 프로필), `data/archive.json`(이전 알림·지원 이력).
모든 공고와 기관명은 실제 형식을 본뜬 합성 예제이고, 프로필의 이름·핸들·지역은 가명 예시(`김하늘`, `@haneul_example`, `한국`)입니다.
전화번호, 실제 이메일, 계좌번호, 주민등록번호는 넣지 않았으며, 모든 처리는 로컬 파일로만 이루어집니다.

## 한계

- **재현 실행과 실제 LLM 실행의 구분** — 위 절을 참고. R/V는 규칙 모델, L1~L4는 한 모델의 한 번의 실행이라 같은 입력에도 같은 도구 순서를 보장하지 않습니다.
- **L 기록의 범위** — L1~L4는 메모리·스킬 파일 추가 전(rev3) 구성으로 실행했습니다.
- **수집** — 입력은 로컬 이벤트 재생입니다. 실제 메일·폴더 감시 수집기는 붙이지 않았습니다(요강이 동등 인정).
- **외부 행동** — 제출·발송 도구는 샌드박스입니다(outbox 영수증·`.eml`). 실제 기관 API·SMTP는 승인 흐름을 그대로 둔 채 교체하면 됩니다.
- **자격 엔진** — 공고문에 적힌 조항만 봅니다. 공고에 없는 서류·암묵 조건은 판단하지 못합니다.
- **초안** — 금액·일정은 제안값이며 "제출 전 확인 필요" 항목으로 표시됩니다.

## 산출물 재생성

```bash
# 기획서 PDF (Playwright Chromium 필요; card_r1.png 스크린샷 + deck.html → A4 10쪽)
python3 scripts/build_deck.py

# PDF 페이지 눈 검수용 픽셀 렌더 + 접촉판 + 푸터 침범 검사
python3 scripts/inspect_pdf.py submission/미리_MIRI_기획서.pdf _rev4_work/deck_rev4 110

# 영상용 슬라이드 5장 (title / structure / features / silence / summary) HTML → PNG
python3 scripts/build_slides.py

# 데모 영상 (edge-tts 음성 합성, ffmpeg 필요): V* 재실행 → 문장별 TTS → 프레임 → MP4
python3 scripts/make_video.py --fresh
```

영상은 문장별 edge-tts 합성 파일을 앞뒤 무음을 잘라 0.3초 간격으로 이어 붙였고, 자막은 내레이션 문장 그대로에
문장 시작 시각이 맞춰집니다. 스크립트(`scripts/build_slides.py`, `scripts/make_video.py`)와 `runs/`의 기록만 있으면 다시 만들 수 있습니다.

## 변경 이력

- **rev1** (2026-12-18 16:01) — 최초 제출 (기획서 10쪽·2분 31초 영상·`--model rule` 기록 5건)
- **rev2** (2026-12-18 16:02) — 제출 상태 반영
- **rev3** (2026-12-18 16:47) — OpenAI Responses API 스트리밍 어댑터와 실 LLM 실행 기록 L1~L4 추가
- **rev4** (2026-12-20) — 운영진 공개 예시(`Agent-Native-Agent/personal-agent-ana` submission-kit) 기준 보완:
  기획서 전면 재구성(보고서체 제목·서문·구조→기능→시나리오→Deep Agents→기록/한계 순서), 영상 재제작(구조·기능·시나리오 순서, 문장 자막, 2분 11초),
  Deep Agents 메모리(`/memory/AGENTS.md`)·스킬 3종 추가, 가명 프로필, 테스트 32건, README 정리

## 라이선스

MIT License — Copyright (c) 2026 CHOI YUNE (wizyune). 전문은 [LICENSE](LICENSE)를 참고하세요.
