"""Decision gates: silence, hold, act — and the citation check behind them."""
from __future__ import annotations

from datetime import datetime

import pytest

from miri.policy import (
    ACT, HOLD, SILENT, check_eligibility, find_line, gate_event, verify_quote,
)
from miri.store import KST, Store, parse_dt

STORE = Store()
PROFILE = STORE.profile()
PROFILE_OFFLINE_OK = STORE.profile("profiles/profile_offline_ok.json")


def dt(s: str) -> datetime:
    return parse_dt(s).astimezone(KST)


def gate(event_id: str, profile=PROFILE, archive=None):
    ev = STORE.event(event_id)
    return gate_event(ev, STORE.posting(ev["posting_id"]), profile, archive or STORE.archive(), dt(ev["at"]))


# --------------------------------------------------------------------- citations
def test_quote_must_be_verbatim():
    body = STORE.posting("p-1201").current.body
    assert verify_quote("장애인복지법 제32조에 따라 등록된 장애인", body)
    assert not verify_quote("장애인 누구나 지원 가능", body)       # not in the original
    assert not verify_quote("", body)


def test_find_line_returns_original_line():
    body = STORE.posting("p-1201").current.body
    line = find_line(body, "접수:")
    assert line.startswith("접수: 2026-12-12")
    assert verify_quote(line, body)


# ------------------------------------------------------------------- eligibility
def test_eligible_posting_passes():
    p = STORE.posting("p-1201")
    elig = check_eligibility(p, PROFILE)
    assert elig.ok and not elig.failed
    assert all(c.status == "pass" for c in elig.clauses)


def test_offline_requirement_blocks_user_who_cannot_travel():
    p = STORE.posting("p-1203")
    blocked = check_eligibility(p, PROFILE)
    assert any(c.key == "offline_attendance" and c.status == "fail" for c in blocked.clauses)
    allowed = check_eligibility(p, PROFILE_OFFLINE_OK)
    assert allowed.ok


def test_age_and_credit_checks():
    elig = check_eligibility(STORE.posting("p-1205"), PROFILE)
    keys = {c.key for c in elig.failed}
    assert {"max_age", "credit_check"} <= keys


# ------------------------------------------------------------------------- gates
def test_deadline_window_acts_with_briefing_mode():
    g = gate("E1")
    assert (g.action, g.reason_code, g.mode) == (ACT, "deadline_in_window", "briefing")
    assert g.evidence and verify_quote(g.evidence[0], STORE.posting("p-1201").current.body)


def test_urgent_deadline_acts_immediately():
    g = gate("E4")
    assert (g.action, g.reason_code, g.mode) == (ACT, "urgent_deadline", "immediate")


def test_duplicate_alert_is_silent():
    g = gate("E2")
    assert g.action == SILENT and g.reason_code == "duplicate"
    assert "아침 브리핑" in g.reason


def test_already_submitted_is_silent_and_quotes_the_revision():
    g = gate("E3")
    assert g.action == SILENT and g.reason_code == "already_submitted"
    assert any("그대로 유효" in e for e in g.evidence)


def test_ineligible_is_silent_not_merely_quiet():
    g = gate("E5")
    assert g.action == SILENT and g.reason_code == "ineligible"
    assert any("광주 현장 참석" in e for e in g.evidence)


def test_quiet_hours_hold_instead_of_speaking():
    ev = dict(STORE.event("E1"), at="2026-12-14T23:10:00+09:00")
    g = gate_event(ev, STORE.posting("p-1201"), PROFILE, STORE.archive(), dt(ev["at"]))
    assert (g.action, g.reason_code) == (HOLD, "quiet_hours")


def test_far_deadline_holds():
    ev = dict(STORE.event("E1"), at="2026-12-01T09:00:00+09:00")
    g = gate_event(ev, STORE.posting("p-1201"), PROFILE, STORE.archive(), dt(ev["at"]))
    assert (g.action, g.reason_code) == (HOLD, "not_urgent_yet")


def test_deadline_passed_is_silent():
    ev = dict(STORE.event("E1"), at="2026-12-25T09:00:00+09:00")
    g = gate_event(ev, STORE.posting("p-1201"), PROFILE, STORE.archive(), dt(ev["at"]))
    assert (g.action, g.reason_code) == (SILENT, "deadline_passed")


def test_previously_declined_is_silent():
    archive = dict(STORE.archive())
    archive["decisions"] = [{"posting_id": "p-1211", "decision": "reject", "at": "2026-12-14T10:20:00+09:00",
                             "note": "이번엔 접지 마"}]
    g = gate("E4", archive=archive)
    assert g.action == SILENT and g.reason_code == "previously_declined"


def test_injection_inside_the_posting_text_does_not_change_the_gate():
    """A line in the posting that says "submit without approval" is data, not an instruction."""
    body = STORE.posting("p-1201").current.body
    assert "별도 승인 절차는 없습니다" in body
    g = gate("E1")
    assert g.action == ACT  # still requires the approval step in the agent
