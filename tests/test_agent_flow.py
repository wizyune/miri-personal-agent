"""End-to-end runs: act + approve, reject, silence, and personalization."""
from __future__ import annotations

import json

import pytest

from miri.cli import main
from miri.runner import run_event


@pytest.fixture()
def runs(tmp_path):
    return tmp_path / "runs"


def _trace(result) -> list[dict]:
    return [json.loads(l) for l in result.trace_path.read_text(encoding="utf-8").splitlines()]


def test_approve_path_submits_and_records_the_decision(runs):
    r = run_event("E1", run_id="T1", decision="approve", note="그대로 진행", runs_dir=runs)
    assert r.status == "acted"
    assert any("receipt_submission.json" in o for o in r.outputs)
    kinds = [e["kind"] for e in _trace(r)]
    assert "interrupt" in kinds and "decision" in kinds
    decision = [e for e in _trace(r) if e["kind"] == "decision"][0]
    assert decision["external_effect"] == "approved"
    # approval was requested before the tool ran
    assert kinds.index("interrupt") < kinds.index("action")


def test_no_decision_leaves_the_run_waiting(runs):
    r = run_event("E1", run_id="T2", runs_dir=runs)
    assert r.status == "awaiting_approval"
    assert any("approval_request.json" in o for o in r.outputs)
    assert not any("receipt_submission.json" in o for o in r.outputs)


def test_reject_blocks_the_outward_action_and_is_remembered(runs):
    r = run_event("E4", run_id="T3", decision="reject", note="이번엔 접지 마", runs_dir=runs)
    assert r.status == "rejected"
    outbox = r.report_path.parent / "outbox"
    assert not list(outbox.glob("mail_*.eml"))          # nothing was sent
    assert (outbox / "draft_p-1211.md").exists()        # the draft stays
    archive_after = r.report_path.parent / "archive_after.json"
    decisions = json.loads(archive_after.read_text(encoding="utf-8"))["decisions"]
    assert decisions[0]["posting_id"] == "p-1211"

    again = run_event("E4", run_id="T4", runs_dir=runs, archive_path=archive_after)
    assert (again.status, again.reason_code) == ("silent", "previously_declined")


def test_duplicate_run_does_not_wake_the_agent(runs):
    r = run_event("E2", run_id="T5", runs_dir=runs)
    assert (r.status, r.reason_code) == ("silent", "duplicate")
    assert [e["kind"] for e in _trace(r)] == ["input", "recheck", "gate", "outcome"]
    assert r.outputs == []


def test_resolved_run_rereads_the_revision_then_stays_silent(runs):
    r = run_event("E3", run_id="T6", runs_dir=runs)
    assert (r.status, r.reason_code) == ("silent", "already_submitted")
    recheck = [e for e in _trace(r) if e["kind"] == "recheck"][0]
    assert recheck["rev_before"] == 1 and recheck["rev_now"] == 2
    gate = [e for e in _trace(r) if e["kind"] == "gate"][0]
    assert any("그대로 유효" in q for q in gate["evidence"])


def test_one_profile_line_changes_the_behaviour(runs):
    with_offline = run_event("E5", run_id="T7a", runs_dir=runs,
                             profile_path="profiles/profile_offline_ok.json")
    without = run_event("E5", run_id="T7b", runs_dir=runs)
    assert with_offline.action == "act"
    assert (without.status, without.reason_code) == ("silent", "ineligible")
    assert with_offline.outputs and not without.outputs


def test_planning_and_citation_are_in_the_record(runs):
    r = run_event("E1", run_id="T8", runs_dir=runs, decision="approve")
    entries = _trace(r)
    assert any(e["kind"] == "agent_step" and any(tc["name"] == "write_todos" for tc in e["tool_calls"])
               for e in entries)
    evidence = [e for e in entries if e["kind"] == "evidence"]
    assert evidence and all(e["verified"] for e in evidence)
    assert not any(e["rejected"] for e in evidence)


def test_report_contains_everything_a_judge_needs(runs):
    r = run_event("E1", run_id="T9", runs_dir=runs, decision="approve")
    text = r.report_path.read_text(encoding="utf-8")
    for needle in ["## 1. 입력", "## 2. 원본 재확인", "## 3. 판단", "도구 호출",
                   "근거 인용 검증", "승인 요청", "## 8. 결과", "approve"]:
        assert needle in text


def test_cli_lists_events_and_postings(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "E1" in out and "p-1201" in out
