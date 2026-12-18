"""Deterministic decision gates for 미리(MIRI).

The LLM may *propose* speaking; nothing leaves the agent unless it passes these
rules. Each gate returns a reason code and the evidence it used, so every
silence and every action can be traced back to a source line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .store import Posting, alert_age_hours, days_left, in_quiet_hours, hours_until_next_window, parse_dt

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"


# --------------------------------------------------------------------- evidence
def normalize(text: str) -> str:
    text = text.replace("\\.", ".").replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def verify_quote(quote: str, body: str) -> bool:
    """A quote is valid only when it appears verbatim in the original text.

    This is the server-side citation check: the agent cannot invent a reason.
    """
    q, b = normalize(quote), normalize(body)
    if not q:
        return False
    return q in b


def find_line(body: str, *keywords: str) -> str:
    """Return the first original line that contains one of the keywords."""
    for line in body.splitlines():
        clean = normalize(line.lstrip("-* ").strip())
        if any(k in clean for k in keywords):
            return clean
    return ""


# ------------------------------------------------------------------ eligibility
@dataclass(frozen=True)
class Clause:
    key: str
    clause: str
    status: str  # pass | fail | unknown
    note: str


@dataclass(frozen=True)
class Eligibility:
    clauses: tuple[Clause, ...]

    @property
    def failed(self) -> tuple[Clause, ...]:
        return tuple(c for c in self.clauses if c.status == FAIL)

    @property
    def unknown(self) -> tuple[Clause, ...]:
        return tuple(c for c in self.clauses if c.status == UNKNOWN)

    @property
    def ok(self) -> bool:
        return not self.failed


def _cap(profile: dict[str, Any], key: str) -> Any:
    caps = profile.get("capabilities", {})
    if key in caps:
        return caps[key]
    prefs = profile.get("preferences", {})
    return prefs.get(key, None)


def check_eligibility(posting: Posting, profile: dict[str, Any]) -> Eligibility:
    """Compare every stated requirement with the user's profile.

    ``demand``/``value`` say what the *posting* asks of an applicant; the profile
    says whether this user can meet it. A missing profile value is UNKNOWN, not a
    silent pass.
    """
    results: list[Clause] = []
    for req in posting.requirements:
        demand = req["demand"]
        want = req.get("value")
        clause = req["clause"]
        have = _cap(profile, demand)

        if demand == "max_age":
            age = profile.get("age")
            if age is None:
                results.append(Clause(demand, clause, UNKNOWN, "프로필에 나이 없음"))
            elif age <= want:
                results.append(Clause(demand, clause, PASS, f"만 {age}세 ≤ 만 {want}세"))
            else:
                results.append(Clause(demand, clause, FAIL, f"만 {age}세 > 만 {want}세"))
            continue
        if demand == "min_age":
            age = profile.get("age")
            if age is None:
                results.append(Clause(demand, clause, UNKNOWN, "프로필에 나이 없음"))
            else:
                ok = age >= want
                results.append(Clause(demand, clause, PASS if ok else FAIL, f"만 {age}세 / 기준 만 {want}세 이상"))
            continue
        if demand == "team_size_max":
            size = profile.get("team_size", 1)
            ok = size <= want
            results.append(Clause(demand, clause, PASS if ok else FAIL, f"팀 {size}인 / 최대 {want}인"))
            continue

        if have is None:
            results.append(Clause(demand, clause, UNKNOWN, f"프로필에 '{demand}' 값 없음"))
            continue
        if bool(have) == bool(want):
            results.append(Clause(demand, clause, PASS, f"'{demand}' = {bool(have)}"))
        else:
            word = "필요" if want else "필요 없음"
            results.append(Clause(demand, clause, FAIL, f"'{demand}' {word}, 사용자는 {bool(have)}"))
    return Eligibility(tuple(results))


# ------------------------------------------------------------------------- gate
ACT, HOLD, SILENT = "act", "hold", "silent"


@dataclass(frozen=True)
class Gate:
    action: str
    reason_code: str
    reason: str
    mode: str = ""          # immediate | briefing | inquiry
    evidence: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "mode": self.mode,
            "evidence": list(self.evidence),
        }


def _material_change(posting: Posting) -> str:
    """What changed between the last two revisions, in plain words."""
    prev, cur = posting.previous, posting.current
    if prev is None:
        return "첫 공고"
    parts = []
    if prev.deadline != cur.deadline:
        parts.append(f"마감 {prev.deadline} → {cur.deadline}")
    if prev.body != cur.body:
        parts.append("본문 변경")
    return ", ".join(parts) or "변경 없음"


def gate_event(
    event: dict[str, Any],
    posting: Posting,
    profile: dict[str, Any],
    archive: dict[str, Any],
    now: datetime,
) -> Gate:
    """Decide whether to act, hold, or stay silent — before any model call."""
    body = posting.current.body
    deadline = posting.deadline_dt()
    prefs = profile.get("preferences", {})

    # 1. deadline already gone
    if deadline <= now:
        return Gate(SILENT, "deadline_passed", f"마감이 지났다 ({posting.current.deadline})",
                    evidence=(find_line(body, "접수:", "마감"),))

    # 2. already applied / submitted → silence (re-read the original to confirm)
    for app in archive.get("applications", []):
        if app["posting_id"] == posting.id and app["status"] in {"applied", "submitted"}:
            support = find_line(body, "그대로 유효", "다시 제출할 필요")
            return Gate(
                SILENT,
                "already_submitted",
                f"이미 {app['at'][:10]}에 접수했다 (상태 {app['status']})",
                evidence=tuple(x for x in (support,) if x),
            )

    # 3. the user already said no
    for dec in archive.get("decisions", []):
        if dec["posting_id"] == posting.id and dec.get("decision") == "reject":
            return Gate(SILENT, "previously_declined",
                        f"{dec['at'][:10]}에 사용자가 이 건을 접었다", evidence=(dec.get("note", ""),))

    # 4. duplicate: same posting (or same fingerprint) already alerted recently
    window = float(prefs.get("duplicate_window_hours", 72))
    for alert in archive.get("alerts", []):
        same = alert["posting_id"] == posting.id or alert.get("fingerprint") == posting.fingerprint
        if same and alert_age_hours(alert["at"], now) <= window:
            return Gate(
                SILENT,
                "duplicate",
                f"{alert['at'][:16].replace('T', ' ')}에 '{alert.get('channel', '알림')}'으로 이미 알렸다 "
                f"({alert_age_hours(alert['at'], now):.0f}시간 전)",
                evidence=(alert.get("title_seen", ""),),
            )

    # 5. eligibility — a deadline does not make an ineligible posting worth a message
    elig = check_eligibility(posting, profile)
    if elig.failed:
        first = elig.failed[0]
        return Gate(
            SILENT,
            "ineligible",
            f"자격 미달: {first.note}",
            evidence=tuple(c.clause for c in elig.failed),
        )

    # 6. material change only — a revision that changes nothing for this user stays quiet
    if event["kind"] == "posting_revised":
        change = _material_change(posting)
        if "변경 없음" in change:
            return Gate(SILENT, "no_material_change", "리비전이 있으나 사용자에게 달라진 것이 없다",
                        evidence=(change,))
        if not prefs.get("notify_extension", False) and "마감" in change and posting.previous:
            return Gate(SILENT, "extension_only", "마감 연장만 있어 재알림하지 않는다", evidence=(change,))

    # 7. quiet hours → hold until morning, not a message now
    quiet = prefs.get("quiet_hours", [])
    if in_quiet_hours(now, quiet):
        return Gate(HOLD, "quiet_hours",
                    f"조용한 시간({quiet[0]}~{quiet[1]}) — {hours_until_next_window(now, quiet):.1f}시간 뒤 아침 브리핑으로 넘긴다")

    # 8. urgency decides the channel: immediate vs. batched briefing
    hours = days_left(deadline, now)
    window_days = float(prefs.get("alert_window_days", 7))
    deadline_line = find_line(body, "접수:", "마감")
    evidence = tuple([deadline_line] + [c.clause for c in elig.clauses if c.status == PASS][:2])
    if hours <= 48:
        return Gate(ACT, "urgent_deadline", f"마감까지 {hours:.0f}시간 — 바로 말한다", mode="immediate", evidence=evidence)
    if hours <= window_days * 24:
        return Gate(ACT, "deadline_in_window", f"마감까지 {hours / 24:.1f}일 — 아침 브리핑에 올린다",
                    mode="briefing", evidence=evidence)
    return Gate(HOLD, "not_urgent_yet", f"마감까지 {hours / 24:.1f}일 — 아직 알림 창 밖", evidence=evidence)


def summary_table(gate: Gate, posting: Posting, now: datetime) -> str:
    left = (posting.deadline_dt() - now).total_seconds() / 3600
    return (
        f"| 항목 | 값 |\n|---|---|\n"
        f"| 공고 | {posting.title} |\n"
        f"| 마감 | {posting.current.deadline} ({left:.1f}시간 남음) |\n"
        f"| 판단 | {gate.action} / {gate.reason_code} |\n"
        f"| 이유 | {gate.reason} |\n"
    )
