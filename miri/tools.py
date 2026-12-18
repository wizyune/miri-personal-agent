"""Tools the agent may use.

Read tools re-read the original text or the previous state before any decision.
Two action tools have external effects and are therefore wrapped by the
human-in-the-loop interrupt in :mod:`miri.agent`; in this repository they write a
receipt into ``outbox/`` instead of contacting a real institution.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

from . import compose
from .policy import Eligibility, Gate, verify_quote
from .policy import check_eligibility as evaluate_eligibility
from .store import Posting, Store, now_iso, parse_dt


class Trace:
    """Append-only run record: input, evidence, tool calls, decision, outcome."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: list[dict[str, Any]] = []
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")

    def add(self, kind: str, **payload: Any) -> dict[str, Any]:
        entry = {"seq": len(self.entries) + 1, "at": now_iso(), "kind": kind, **payload}
        self.entries.append(entry)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [e for e in self.entries if e["kind"] == kind]


@dataclass
class RunContext:
    store: Store
    posting: Posting
    event: dict[str, Any]
    profile: dict[str, Any]
    gate: Gate
    eligibility: Eligibility
    trace: Trace
    outbox: Path
    now: datetime
    scenario: str = "submit"
    draft_path: str = ""
    card_path: str = ""

    def deadline_left(self) -> float:
        return (self.posting.deadline_dt() - self.now).total_seconds() / 3600


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(path.parents[2]))
    except Exception:  # pragma: no cover - display only
        return str(path)


def make_tools(ctx: RunContext) -> list:
    """Build the tool set bound to one run."""

    @tool
    def read_posting(posting_id: str) -> str:
        """Read a posting's original text as it stands now (latest revision, with hash)."""
        posting = ctx.store.posting(posting_id)
        cur = posting.current
        text = (
            f"{posting.header()}\n"
            f"제목: {posting.title}\n\n--- 원문 (rev {cur.rev}) ---\n{cur.body}\n--- 원문 끝 ---\n"
        )
        ctx.trace.add("tool", name="read_posting", args={"posting_id": posting_id},
                      ok=True, result=f"rev {cur.rev}, sha256 {cur.body_hash}, {len(cur.body)}자")
        return text

    @tool
    def list_postings() -> str:
        """List every posting the agent can see, with deadline and revision."""
        lines = [
            f"- {p.id} | {p.title} | 마감 {p.current.deadline} | rev {p.current.rev}"
            for p in ctx.store.all_postings()
        ]
        ctx.trace.add("tool", name="list_postings", args={}, ok=True, result=f"{len(lines)}건")
        return "\n".join(lines)

    @tool
    def read_profile() -> str:
        """Read the user's goals, preferences, capabilities and history."""
        profile = ctx.profile
        payload = {
            "user": profile.get("user"),
            "goals": profile.get("goals"),
            "preferences": profile.get("preferences"),
            "capabilities": profile.get("capabilities"),
            "age": profile.get("age"),
            "history": profile.get("history"),
        }
        ctx.trace.add("tool", name="read_profile", args={}, ok=True, result="프로필 로드")
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @tool
    def check_archive(posting_id: str) -> str:
        """Check what was already alerted, applied or declined for this posting."""
        archive = ctx.store.archive()
        hits = {
            "alerts": [a for a in archive.get("alerts", []) if a["posting_id"] == posting_id],
            "applications": [a for a in archive.get("applications", []) if a["posting_id"] == posting_id],
            "decisions": [d for d in archive.get("decisions", []) if d["posting_id"] == posting_id],
        }
        total = sum(len(v) for v in hits.values())
        ctx.trace.add("tool", name="check_archive", args={"posting_id": posting_id},
                      ok=True, result=f"기록 {total}건")
        if total == 0:
            return "기록 없음 — 이 공고를 알린 적도, 지원한 적도 없다."
        return json.dumps(hits, ensure_ascii=False, indent=2)

    @tool
    def check_eligibility(posting_id: str) -> str:
        """Compare each requirement clause with the user's profile. Read-only."""
        posting = ctx.store.posting(posting_id)
        elig = evaluate_eligibility(posting, ctx.profile)
        lines = []
        for c in elig.clauses:
            mark = {"pass": "PASS", "fail": "FAIL", "unknown": "UNKNOWN"}[c.status]
            lines.append(f"[{mark}] {c.clause} — {c.note}")
        verdict = "자격 충족" if elig.ok else "자격 미달"
        ctx.trace.add("tool", name="check_eligibility",
                      args={"posting_id": posting_id}, ok=True,
                      result=f"{verdict} ({len(elig.clauses)}개 조항)")
        return f"{verdict}\n" + "\n".join(lines)

    @tool
    def write_briefing_card(posting_id: str, headline: str, why_now: str, bullets: str,
                            next_action: str, evidence: str) -> str:
        """Write the briefing card the user will read. `bullets` and `evidence` are '|' separated.

        Every evidence line must be copied from the posting's original text; the
        tool rejects quotes it cannot find, so the card cannot cite an invented reason.
        """
        posting = ctx.store.posting(posting_id)
        body = posting.current.body
        quotes = [x.strip() for x in evidence.split("|") if x.strip()]
        verified = [q for q in quotes if verify_quote(q, body)]
        rejected = [q for q in quotes if q not in verified]
        ctx.trace.add("evidence", posting_id=posting_id, rev=posting.current.rev,
                      quotes=verified, rejected=rejected,
                      verified=bool(verified) and not rejected)
        if rejected:
            return ("EVIDENCE_REJECTED: 다음 인용문은 원문에서 찾을 수 없다. 인용을 고치거나 빼고 다시 써라: "
                    + " / ".join(rejected))
        b = compose.Briefing(
            headline=headline,
            why_now=why_now,
            bullets=[x.strip() for x in bullets.split("|") if x.strip()],
            evidence=verified,
            next_action=next_action,
        )
        slug = posting.id
        card_html = ctx.outbox / f"briefing_{slug}.html"
        card_json = ctx.outbox / f"briefing_{slug}.json"
        card_html.write_text(compose.card_html(b, posting, ctx.gate), encoding="utf-8")
        card_json.write_text(json.dumps({
            "posting_id": posting.id, "headline": headline, "why_now": why_now,
            "bullets": b.bullets, "evidence": verified, "next_action": next_action,
            "rev": posting.current.rev, "reason_code": ctx.gate.reason_code,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        ctx.card_path = _rel(card_html)
        ctx.trace.add("tool", name="write_briefing_card", args={"posting_id": posting_id},
                      ok=True, result=f"{_rel(card_html)} (근거 {len(verified)}건 검증)")
        return f"CARD_PATH: {_rel(card_html)}\n근거 {len(verified)}건이 원문과 일치함을 확인했다."

    @tool
    def write_draft(posting_id: str, content_md: str = "") -> str:
        """Write the application draft into outbox. Empty content_md uses the built-in template."""
        posting = ctx.store.posting(posting_id)
        elig = evaluate_eligibility(posting, ctx.profile)
        text = content_md.strip() or compose.draft_markdown(posting, ctx.profile, ctx.gate, elig)
        path = ctx.outbox / f"draft_{posting.id}.md"
        path.write_text(text, encoding="utf-8")
        ctx.draft_path = _rel(path)
        ctx.trace.add("tool", name="write_draft", args={"posting_id": posting_id},
                      ok=True, result=f"{_rel(path)} ({len(text)}자)")
        return f"DRAFT_PATH: {_rel(path)}\n{len(text)}자, 제출 전 확인 항목 3개 포함."

    @tool
    def submit_application(posting_id: str, draft_path: str) -> str:
        """Submit an application to the institution. External effect — requires approval."""
        posting = ctx.store.posting(posting_id)
        receipt = {
            "type": "submission_receipt",
            "sandbox": True,
            "posting_id": posting.id,
            "title": posting.title,
            "draft_path": draft_path,
            "submitted_at": now_iso(),
            "to": posting.source,
            "note": "샌드박스 영수증 — 실제 기관에는 전송하지 않았다.",
        }
        path = ctx.outbox / "receipt_submission.json"
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        ctx.trace.add("action", name="submit_application", posting_id=posting.id,
                      args={"draft_path": draft_path}, result=_rel(path))
        return f"SUBMISSION_OK: {_rel(path)} (샌드박스 영수증, 실제 전송 없음)"

    @tool
    def send_message(to: str, subject: str, body: str) -> str:
        """Send an email to an outside person. External effect — requires approval."""
        safe = re.sub(r"[^0-9a-zA-Z]+", "-", subject)[:40].strip("-") or "mail"
        path = ctx.outbox / f"mail_{safe}.eml"
        path.write_text(f"To: {to}\nSubject: {subject}\n\n{body}\n", encoding="utf-8")
        ctx.trace.add("action", name="send_message", to=to, subject=subject, result=_rel(path))
        return f"MAIL_OK: {_rel(path)} (샌드박스, 실제 발송 없음)"

    return [
        read_posting, list_postings, read_profile, check_archive, check_eligibility,
        write_briefing_card, write_draft, submit_application, send_message,
    ]
