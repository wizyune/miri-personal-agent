"""Tools: drafts, cards, the citation check, and the sandbox receipts."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from miri.policy import check_eligibility, gate_event
from miri.store import KST, Store, parse_dt
from miri.tools import RunContext, Trace, make_tools

STORE = Store()


def ctx_for(tmp_path: Path, event_id: str = "E1", profile=None) -> RunContext:
    ev = STORE.event(event_id)
    posting = STORE.posting(ev["posting_id"])
    now = parse_dt(ev["at"]).astimezone(KST)
    prof = profile or STORE.profile()
    gate = gate_event(ev, posting, prof, STORE.archive(), now)
    outbox = tmp_path / "outbox"
    outbox.mkdir(exist_ok=True)
    return RunContext(
        store=STORE, posting=posting, event=ev, profile=prof, gate=gate,
        eligibility=check_eligibility(posting, prof), trace=Trace(tmp_path / "trace.jsonl"),
        outbox=outbox, now=now, scenario="submit",
    )


def tool_map(ctx: RunContext) -> dict:
    return {t.name: t for t in make_tools(ctx)}


def test_read_posting_returns_original_with_hash(tmp_path):
    tools = tool_map(ctx_for(tmp_path))
    text = tools["read_posting"].invoke({"posting_id": "p-1201"})
    assert "rev 1" in text and "sha256" in text
    assert "장애인복지법 제32조" in text


def test_briefing_card_rejects_invented_evidence(tmp_path):
    tools = tool_map(ctx_for(tmp_path))
    out = tools["write_briefing_card"].invoke({
        "posting_id": "p-1201",
        "headline": "테스트",
        "why_now": "테스트",
        "bullets": "a | b",
        "next_action": "제출 전 확인",
        "evidence": "장애인 누구나 지원 가능 | 접수: 2026-12-12 ~ 2026-12-19 18:00",
    })
    assert out.startswith("EVIDENCE_REJECTED")
    assert not list((tmp_path / "outbox").glob("*.html"))


def test_briefing_card_accepts_verbatim_evidence(tmp_path):
    ctx = ctx_for(tmp_path)
    tools = tool_map(ctx)
    out = tools["write_briefing_card"].invoke({
        "posting_id": "p-1201",
        "headline": "2026 장애인 창업 아이디어 공모전 — 마감 5일",
        "why_now": "메일로 새 공고가 들어왔다",
        "bullets": "마감 12-19 18:00 | 자격 3/3 충족",
        "next_action": "초안 확인 후 제출 승인",
        "evidence": "장애인복지법 제32조에 따라 등록된 장애인",
    })
    assert out.startswith("CARD_PATH:")
    html = (tmp_path / "outbox" / "briefing_p-1201.html").read_text(encoding="utf-8")
    assert "미리가 먼저 챙겼습니다" in html
    assert "장애인복지법 제32조" in html


def test_draft_has_no_blank_sections(tmp_path):
    tools = tool_map(ctx_for(tmp_path))
    out = tools["write_draft"].invoke({"posting_id": "p-1201", "content_md": ""})
    assert out.startswith("DRAFT_PATH:")
    text = (tmp_path / "outbox" / "draft_p-1201.md").read_text(encoding="utf-8")
    for heading in ["문제 정의", "해결 방식", "실행 계획", "자금 사용 계획", "제출 전 확인 필요"]:
        assert heading in text


def test_submit_and_send_write_sandbox_receipts_only(tmp_path):
    tools = tool_map(ctx_for(tmp_path))
    receipt = tools["submit_application"].invoke({"posting_id": "p-1201", "draft_path": "outbox/draft_p-1201.md"})
    assert "SUBMISSION_OK" in receipt and "실제 전송 없음" in receipt
    mail = tools["send_message"].invoke({"to": "a@example.org", "subject": "테스트", "body": "본문"})
    assert "MAIL_OK" in mail
    assert (tmp_path / "outbox" / "receipt_submission.json").exists()
