"""Content the agent produces: briefing card, application draft, inquiry mail.

In replay mode these templates are what the rule-based model fills in. With a
real LLM the same tools receive the model's own text instead; the tools and the
citation check do not change.
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .policy import Eligibility, Gate
from .store import Posting


@dataclass
class Briefing:
    headline: str
    why_now: str
    bullets: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    next_action: str = ""
    effort_hours: int = 2


def briefing(posting: Posting, gate: Gate, elig: Eligibility, profile: dict[str, Any],
             now: datetime, event: dict[str, Any]) -> Briefing:
    hours = (posting.deadline_dt() - now).total_seconds() / 3600
    deadline_txt = posting.current.deadline.replace("T", " ")[:16]
    if hours <= 48:
        when = f"마감까지 {hours:.0f}시간"
    else:
        when = f"마감까지 {hours / 24:.1f}일"
    goal = profile.get("goals", ["현금 흐름 만들기"])[0]
    bullets = [
        f"{when} · {deadline_txt} 마감",
        f"자격 {len([c for c in elig.clauses if c.status == 'pass'])}/{len(elig.clauses)} 조항 충족"
        + (f", 확인 필요 {len(elig.unknown)}건" if elig.unknown else ""),
        f"목표 '{goal}'와 연결되는 사업이다",
    ]
    return Briefing(
        headline=f"{posting.title} — {when}",
        why_now=f"{event['channel']}으로 새 공고가 들어왔고, 원문을 다시 읽어 자격을 대조했다.",
        bullets=bullets,
        evidence=list(gate.evidence),
        next_action="신청서 초안을 준비해 두었다. 제출은 대표 확인 뒤에 한다.",
        effort_hours=3,
    )


def card_html(b: Briefing, posting: Posting, gate: Gate) -> str:
    """A single-file card that can be read on a phone."""
    li = "\n".join(f"      <li>{html.escape(x)}</li>" for x in b.bullets)
    ev = "\n".join(f"        <blockquote>{html.escape(x)}</blockquote>" for x in b.evidence)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>미리 브리핑 — {html.escape(posting.title)}</title>
<style>
  :root {{ --ink:#111418; --mute:#5b6470; --line:#e3e7ee; --accent:#1f6f52; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:28px 20px 40px; background:#f4f6f9; color:var(--ink);
         font-family:"Noto Sans KR","Apple SD Gothic Neo",system-ui,sans-serif; }}
  .card {{ max-width:520px; margin:0 auto; background:#fff; border:1px solid var(--line);
           border-radius:18px; padding:22px 22px 26px; box-shadow:0 10px 30px rgba(17,20,24,.06); }}
  .who {{ display:flex; align-items:center; gap:8px; font-size:12px; color:var(--mute); }}
  .dot {{ width:7px; height:7px; border-radius:50%; background:var(--accent); }}
  h1 {{ font-size:19px; line-height:1.4; margin:14px 0 6px; letter-spacing:-.2px; }}
  .why {{ font-size:13px; color:var(--mute); margin:0 0 14px; }}
  ul {{ margin:0 0 14px; padding-left:18px; font-size:14px; line-height:1.75; }}
  .label {{ font-size:11px; font-weight:700; color:var(--accent); letter-spacing:.08em; text-transform:uppercase; }}
  blockquote {{ margin:6px 0; padding:8px 10px; background:#f7f9fb; border-left:3px solid var(--accent);
                font-size:12.5px; color:#2b3440; line-height:1.6; }}
  .next {{ margin-top:16px; padding:12px 14px; border:1px dashed #c9d3df; border-radius:12px;
           font-size:13px; line-height:1.6; }}
  .foot {{ margin-top:14px; font-size:11px; color:var(--mute); }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; background:#eef6f2; color:var(--accent);
            font-size:11px; font-weight:700; }}
</style></head>
<body>
  <div class="card">
    <div class="who"><span class="dot"></span> 미리가 먼저 챙겼습니다 · {html.escape(gate.reason_code)}</div>
    <h1>{html.escape(b.headline)}</h1>
    <p class="why">{html.escape(b.why_now)}</p>
    <ul>
{li}
    </ul>
    <div class="label">근거 (공고 원문)</div>
{ev}
    <div class="next"><span class="badge">다음 단계</span><br>{html.escape(b.next_action)}</div>
    <div class="foot">{html.escape(posting.source)} · {html.escape(posting.id)} · 근거는 모두 원문에서 다시 확인함</div>
  </div>
</body></html>
"""


DRAFT_SECTIONS = ["문제 정의", "해결 방식", "실행 계획", "자금 사용 계획"]


def draft_markdown(posting: Posting, profile: dict[str, Any], gate: Gate, elig: Eligibility) -> str:
    user = profile.get("user", {}).get("name", "신청자")
    team = profile.get("user", {}).get("team", "")
    goals = profile.get("goals", [])
    passed = [c for c in elig.clauses if c.status == "pass"]
    evidence = "\n".join(f"> {c.clause}\n> — 자격 조항 충족: {c.note}" for c in passed)
    return f"""# {posting.title} — 신청서 초안

- 신청자: {user} ({team})
- 공고: {posting.id} / {posting.source}
- 마감: {posting.current.deadline.replace('T', ' ')[:16]}
- 작성: 미리(MIRI) 초안 v1 — 제출 전 대표 확인 필요

## 1. 문제 정의
장애인 구직자와 예비창업자는 공고마다 자격 조항이 다르고, 수행 가능성(정밀 작업·양손 작업·이동)을
매번 직접 대조해야 한다. 확인에 쓰는 시간이 실제 지원 시간보다 길고, 자격이 맞지 않는 공고에
지원해 탈락 이력만 쌓이는 일이 반복된다.

## 2. 해결 방식
공고 원문을 읽어 자격 조항을 사용자 조건과 하나씩 대조하고, 수행 가능성 지수로 정렬한 뒤
바로 쓸 수 있는 신청 초안까지 준비한다. 사용자가 확정한 값만 제출한다.

## 3. 실행 계획
| 주차 | 할 일 | 확인할 것 |
|---|---|---|
| 1주 | 공고 수집 범위 확정, 자격 조항 스키마 정리 | 사용자 조건 입력 |
| 2~3주 | 수행 가능성 지수 계산과 화면 연결 | 지수 가중치 검토 |
| 4주 | 3개 기관 시범 적용 | 제출 전 승인 흐름 점검 |

## 4. 자금 사용 계획
| 항목 | 금액(원) | 비고 |
|---|---|---|
| 개발 인건비 | 3,000,000 | 1인 개발, 2개월 |
| 서버·API | 600,000 | 월 30만 원 × 2개월 |
| 사용자 인터뷰·검증 | 400,000 | 10명 |
| 합계 | 4,000,000 | 상금 규모에 맞춘 제안값 |

## 5. 근거 (공고 원문 인용)
{evidence}

## 6. 제출 전 확인 필요
- [ ] 사업자 정보(등록번호)와 대표자 인적사항 최종 확인
- [ ] 자금 사용 계획 금액은 제안값 — 실제 견적 확인
- [ ] 목표 연결: {', '.join(goals) if goals else '프로필 목표 없음'}
"""


def inquiry_email(posting: Posting, profile: dict[str, Any]) -> tuple[str, str]:
    user = profile.get("user", {}).get("name", "신청자")
    subject = f"[문의] {posting.title} 제출 서류 형식 안내 요청"
    body = f"""안녕하세요, {posting.source} 담당자님.

{posting.title}({posting.id}) 공고를 보고 문의드립니다.
"제출 서류 형식은 담당자 메일 문의로 안내한다"고 되어 있어 아래 두 가지만 확인 부탁드립니다.

1. 예비창업자도 신청 가능한지, 사업자등록 전 제출 서류가 따로 있는지
2. 상세페이지 제작 지원 범위(직접 제작 / 템플릿 제공)와 일정

회신 주시면 마감 전에 준비해 접수하겠습니다. 감사합니다.

{user} 드림
"""
    return subject, body
