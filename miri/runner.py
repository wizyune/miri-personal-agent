"""Run one event end to end and leave a trace a judge can follow."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langgraph.types import Command

from .agent import approval_request, build_agent
from .policy import check_eligibility, gate_event
from .store import KST, Store, load_archive, now_iso, parse_dt, save_archive
from .tools import RunContext, Trace

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"

SCENARIO_BY_EVENT = {"E4": "ask_send"}


def _safe_rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


@dataclass
class RunResult:
    run_id: str
    event_id: str
    status: str
    reason_code: str
    action: str
    trace_path: Path
    report_path: Path
    outputs: list[str] = field(default_factory=list)
    final_text: str = ""
    approval: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "event_id": self.event_id,
            "status": self.status,
            "action": self.action,
            "reason_code": self.reason_code,
            "trace": _safe_rel(self.trace_path),
            "report": _safe_rel(self.report_path),
            "outputs": self.outputs,
            "final_text": self.final_text,
            "approval": self.approval,
        }


def _event_prompt(event: dict[str, Any], posting_title: str) -> str:
    return (
        f"[이벤트 {event['id']}] {event['kind']} · {event['channel']} · {event['at']}\n"
        f"제목: {event['subject']}\n"
        f"공고 ID: {event['posting_id']} ({posting_title})\n"
        f"보낸 곳: {event['origin']}\n"
        f"본문:\n{event['raw']}\n\n"
        "이 이벤트를 처리해라. 지금 말할 이유가 없으면 아무것도 하지 말고 이유만 남겨라."
    )


def _log_messages(trace: Trace, messages: list[BaseMessage], start: int = 0) -> int:
    """Record every step the agent took (Deep Agents loop), once."""
    logged = start
    for m in messages[start:]:
        logged += 1
        if isinstance(m, AIMessage) and m.tool_calls:
            trace.add("agent_step", tool_calls=[
                {"name": tc["name"], "args": tc["args"]} for tc in m.tool_calls
            ])
        elif isinstance(m, AIMessage) and m.content:
            text = m.content if isinstance(m.content, str) else str(m.content)
            trace.add("agent_text", text=text.strip()[:1200])
    return logged


def _report(run_id: str, event: dict[str, Any], posting, gate, trace: Trace,
            status: str, final_text: str, outbox: Path, approval: list[dict[str, Any]],
            decision: str | None) -> str:
    tools = trace.of("tool")
    actions = trace.of("action")
    evidence = trace.of("evidence")
    recheck = trace.of("recheck")
    lines = [
        f"# 실행 기록 {run_id}",
        "",
        f"- 상태: **{status}**",
        f"- 이벤트: {event['id']} · {event['kind']} · {event['channel']} · {event['at']}",
        f"- 공고: {posting.id} {posting.title} ({posting.source})",
        f"- 마감: {posting.current.deadline} · rev {posting.current.rev}",
        "",
        "## 1. 입력",
        "",
        f"> {event['subject']}",
        "",
        f"보낸 곳: {event['origin']}",
        "",
        "## 2. 원본 재확인",
        "",
    ]
    if recheck:
        r = recheck[-1]
        lines += [
            f"- 읽은 리비전: rev {r['rev_now']} (sha256 {r['body_sha256']})",
            f"- 이전 리비전: {('rev %s' % r['rev_before']) if r.get('rev_before') else '없음(첫 공고)'}",
            f"- 마감: {r.get('deadline_before') or '-'} → {r['deadline_now']}",
            "",
        ]
    lines += ["## 3. 판단", "", f"- 결과: `{gate.action}` / `{gate.reason_code}`", f"- 이유: {gate.reason}", ""]
    if gate.evidence:
        lines += ["근거(원문):", ""]
        lines += [f"> {e}" for e in gate.evidence if e]
        lines += [""]
    steps = [s for s in trace.of("agent_step") if any(
        tc["name"] in {"write_todos", "write_file", "edit_file"} for tc in s["tool_calls"])]
    if steps:
        lines += ["## 4. Deep Agents가 세운 계획", ""]
        for s in steps:
            for tc in s["tool_calls"]:
                if tc["name"] == "write_todos":
                    for todo in tc["args"].get("todos", []):
                        lines.append(f"- [ ] {todo.get('content')}")
        lines += [""]
    lines += ["## 5. 도구 호출", ""]
    if tools or actions:
        lines += ["| # | 도구 | 결과 |", "|---|---|---|"]
        for i, t in enumerate(tools + actions, 1):
            lines.append(f"| {i} | `{t.get('name')}` | {t.get('result', '')} |")
    else:
        lines.append("도구 호출 없음 (규칙 게이트에서 조용히 기록)")
    lines += [""]
    if evidence:
        lines += ["## 6. 근거 인용 검증", ""]
        for e in evidence:
            ok = "통과" if e["verified"] else "거부"
            lines.append(f"- rev {e['rev']} · {ok} · 인용 {len(e['quotes'])}건")
            lines += [f"  - {q}" for q in e["quotes"]]
            if e["rejected"]:
                lines += [f"  - 거부됨: {q}" for q in e["rejected"]]
        lines += [""]
    if approval:
        lines += ["## 7. 승인 요청", ""]
        for a in approval:
            lines.append(f"- 도구 `{a['tool']}` 인자 {json.dumps(a['args'], ensure_ascii=False)[:300]}")
        lines.append(f"- 사용자 결정: **{decision or '대기'}**")
        lines += [""]
    lines += ["## 8. 결과", ""]
    files = sorted(p for p in outbox.rglob("*") if p.is_file())
    if files:
        lines += [f"- `{_safe_rel(p)}`" for p in files]
    elif gate.action == "silent":
        lines.append("- 없음 — 사용자에게 아무 메시지도 보내지 않았다(침묵).")
    else:
        lines.append("- 없음")
    if final_text:
        lines += ["", "에이전트 마지막 발화:", "", f"> {final_text.replace(chr(10), chr(10) + '> ')}"]
    lines.append("")
    return "\n".join(lines)


def run_event(
    event_id: str,
    *,
    run_id: str | None = None,
    profile_path: str | Path | None = None,
    decision: str = "none",
    note: str = "",
    model_spec: str = "rule",
    data_dir: Path | str | None = None,
    runs_dir: Path | str | None = None,
    archive_path: Path | str | None = None,
    clean: bool = True,
) -> RunResult:
    data_dir = Path(data_dir) if data_dir else ROOT / "data"
    store = Store(data_dir)
    runs_dir = Path(runs_dir) if runs_dir else RUNS
    archive_file = Path(archive_path) if archive_path else data_dir / "archive.json"
    archive = load_archive(archive_file)

    event = store.event(event_id)
    posting = store.posting(event["posting_id"])
    profile = store.profile(profile_path) if profile_path else store.profile()
    now = parse_dt(event["at"])

    run_id = run_id or f"{event_id}-{datetime.now(KST).strftime('%m%d-%H%M%S')}"
    run_dir = runs_dir / run_id
    outbox = run_dir / "outbox"
    if clean and run_dir.exists():
        shutil.rmtree(run_dir)
    outbox.mkdir(parents=True, exist_ok=True)
    trace = Trace(run_dir / "trace.jsonl")

    trace.add("input", event=event)
    prev = posting.previous
    trace.add(
        "recheck",
        posting_id=posting.id,
        rev_before=prev.rev if prev else None,
        rev_now=posting.current.rev,
        body_sha256=posting.current.body_hash,
        deadline_before=prev.deadline if prev else None,
        deadline_now=posting.current.deadline,
        source=posting.canonical_url,
    )

    gate = gate_event(event, posting, profile, archive, now)
    trace.add("gate", **gate.as_dict())

    if gate.action != "act":
        status = "silent" if gate.action == "silent" else "hold"
        trace.add("outcome", status=status, reason_code=gate.reason_code,
                  message_sent=False, outputs=[])
        report = _report(run_id, event, posting, gate, trace, status, "", outbox, [], None)
        (run_dir / "report.md").write_text(report, encoding="utf-8")
        result = RunResult(run_id, event_id, status, gate.reason_code, gate.action,
                           trace.path, run_dir / "report.md")
        (run_dir / "result.json").write_text(
            json.dumps(result.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    final_text = ""
    ctx = RunContext(
        store=store, posting=posting, event=event, profile=profile, gate=gate,
        eligibility=check_eligibility(posting, profile), trace=trace, outbox=outbox,
        now=now, scenario=SCENARIO_BY_EVENT.get(event_id, "submit"),
    )
    agent = build_agent(ctx, model_spec=model_spec, scenario=ctx.scenario)
    cfg = {"configurable": {"thread_id": run_id}}
    state = agent.invoke({"messages": [{"role": "user", "content": _event_prompt(event, posting.title)}]}, cfg)
    logged = _log_messages(trace, state["messages"])

    interrupted = state.get("__interrupt__")
    if interrupted:
        approval = approval_request(interrupted[0].value)
        trace.add("interrupt", requests=approval,
                  allowed_decisions=[d for r in (interrupted[0].value.get("review_configs") or [])
                                     for d in r.get("allowed_decisions", [])])
        (outbox / "approval_request.json").write_text(
            json.dumps({"run_id": run_id, "posting_id": posting.id, "requests": approval},
                       ensure_ascii=False, indent=2), encoding="utf-8")

    if interrupted and decision in {"approve", "reject"}:
        trace.add("decision", decision=decision, by="user", note=note,
                  at=now_iso(), external_effect=("approved" if decision == "approve" else "blocked"))
        state = agent.invoke(
            Command(resume={"decisions": [{"type": decision, "message": note or "사용자 결정"}]}), cfg)
        logged = _log_messages(trace, state["messages"], logged)
        interrupted = state.get("__interrupt__")

    messages = state["messages"]
    for m in reversed(messages):
        if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content.strip():
            final_text = m.content.strip().replace(str(ROOT / "runs") + "/", "runs/")
            break

    outputs = [_safe_rel(p) for p in sorted(outbox.rglob("*")) if p.is_file()]
    if interrupted and decision == "none":
        status = "awaiting_approval"
    elif decision == "reject":
        status = "rejected"
    elif decision == "approve":
        status = "acted"
    else:
        status = "acted" if any(t.get("name") for t in trace.of("action")) else "awaiting_approval"

    trace.add("outcome", status=status, reason_code=gate.reason_code,
              message_sent=bool(trace.of("action")), outputs=outputs)

    if decision in {"approve", "reject"}:
        after = json.loads(json.dumps(archive, ensure_ascii=False))
        if decision == "reject":
            after.setdefault("decisions", []).append(
                {"posting_id": posting.id, "decision": "reject", "at": now_iso(), "note": note})
        else:
            after.setdefault("applications", []).append(
                {"posting_id": posting.id, "status": "applied", "at": now_iso(),
                 "channel": "미리(승인 후 샌드박스 제출)", "note": note or "승인 후 제출"})
        save_archive(run_dir / "archive_after.json", after)

    report = _report(run_id, event, posting, gate, trace, status, final_text, outbox, approval, decision)
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    (run_dir / "result.json").write_text(
        json.dumps(RunResult(run_id, event_id, status, gate.reason_code, gate.action,
                             trace.path, run_dir / "report.md", outputs, final_text, approval).as_dict(),
                   ensure_ascii=False, indent=2), encoding="utf-8")

    return RunResult(run_id, event_id, status, gate.reason_code, gate.action,
                     trace.path, run_dir / "report.md", outputs, final_text, approval)


def build_index(runs_dir: Path | str = RUNS) -> str:
    runs_dir = Path(runs_dir)
    core, extra = [], []
    for result_file in sorted(runs_dir.glob("*/result.json")):
        d = json.loads(result_file.read_text(encoding="utf-8"))
        row = (f"| [{d['run_id']}]({d['run_id']}/report.md) | {d['event_id']} | {d['status']} | "
               f"{d['action']}/{d['reason_code']} | {len(d['outputs'])}개 |")
        (core if d["run_id"].startswith("R") else extra).append(row)
    head = ["| 기록 | 이벤트 | 상태 | 판단 | 결과물 |", "|---|---|---|---|---|"]
    text = ["# 실행 기록 모음", "", "## 핵심 기록 — 제출용 5건 (R5는 프로필 2종으로 두 번)", ""]
    text += head + sorted(core)
    if extra:
        text += ["", "## 영상 촬영용 재실행 (V*) — 데모 영상에 나온 그대로의 실행", ""]
        text += head + sorted(extra)
    out = "\n".join(text) + "\n"
    (runs_dir / "index.md").write_text(out, encoding="utf-8")
    return out
