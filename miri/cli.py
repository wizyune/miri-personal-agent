"""Command line for 미리(MIRI)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .runner import ROOT, RUNS, build_index, run_event
from .store import Store


def cmd_list(args: argparse.Namespace) -> int:
    store = Store()
    print("이벤트")
    for ev in store.events():
        p = store.posting(ev["posting_id"])
        print(f"  {ev['id']}  {ev['at'][:16]}  {ev['kind']:<15} {p.id}  {p.title}  [{ev['channel']}]")
    print("\n공고")
    for p in store.all_postings():
        print(f"  {p.id}  rev {p.current.rev}  마감 {p.current.deadline}  {p.title}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    result = run_event(
        args.event,
        run_id=args.id,
        profile_path=args.profile,
        decision=args.decision,
        note=args.note,
        model_spec=args.model,
        archive_path=args.archive,
    )
    d = result.as_dict()
    print(f"\n실행 {d['run_id']} → {d['status']} ({d['action']}/{d['reason_code']})")
    for line in result.final_text.splitlines():
        print(f"  {line}")
    for out in d["outputs"]:
        print(f"  · {out}")
    print(f"  trace: {d['trace']}")
    print(f"  report: {d['report']}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """The five recorded runs: act, duplicate, resolved, rejected, personalized."""
    plan = [
        ("R1", "E1", "approve", "제출 승인 — 그대로 진행", None),
        ("R2", "E2", None, "", None),
        ("R3", "E3", None, "", None),
        ("R4", "E4", "reject", "이번엔 접지 마. 자료 형식은 나중에 직접 물어볼게", None),
        ("R5a", "E5", None, "", "profiles/profile_offline_ok.json"),
        ("R5b", "E5", None, "", None),
    ]
    summary = []
    for run_id, event_id, decision, note, profile in plan:
        result = run_event(
            event_id,
            run_id=run_id,
            profile_path=profile,
            decision=decision or "none",
            note=note,
            model_spec=args.model,
        )
        summary.append((run_id, event_id, result.status, result.reason_code, len(result.outputs)))
        print(f"{run_id:>4}  {event_id}  {result.status:<17} {result.reason_code:<22} 결과물 {len(result.outputs)}개")
    build_index()
    print("\n" + (RUNS / "index.md").read_text(encoding="utf-8"))
    return 0


def cmd_runs(args: argparse.Namespace) -> int:
    print(build_index())
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    path = RUNS / args.run_id / "report.md"
    if not path.exists():
        print(f"기록 없음: {args.run_id}", file=sys.stderr)
        return 1
    print(path.read_text(encoding="utf-8"))
    return 0


def cmd_trace(args: argparse.Namespace) -> int:
    path = RUNS / args.run_id / "trace.jsonl"
    if not path.exists():
        print(f"기록 없음: {args.run_id}", file=sys.stderr)
        return 1
    for line in path.read_text(encoding="utf-8").splitlines():
        print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="miri", description="미리(MIRI) — 먼저 챙기는 개인 에이전트")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="이벤트·공고 목록")
    p_list.set_defaults(func=cmd_list)

    p_run = sub.add_parser("run", help="이벤트 하나 실행")
    p_run.add_argument("--event", required=True, help="E1 ~ E5")
    p_run.add_argument("--id", default=None, help="기록 이름 (예: R1)")
    p_run.add_argument("--profile", default=None, help="프로필 파일 경로")
    p_run.add_argument("--decision", default="none", choices=["none", "approve", "reject"])
    p_run.add_argument("--note", default="")
    p_run.add_argument(
        "--model", default="rule",
        help="rule | responses:<model> (OpenAI Responses API 스트리밍, OPENAI_BASE_URL·OPENAI_API_KEY) | init_chat_model 규격",
    )
    p_run.add_argument("--archive", default=None, help="이력 파일 경로(다른 시점 재현용)")
    p_run.set_defaults(func=cmd_run)

    p_demo = sub.add_parser("demo", help="기록 5건(R1~R5) 한 번에 재생")
    p_demo.add_argument("--model", default="rule")
    p_demo.set_defaults(func=cmd_demo)

    p_runs = sub.add_parser("runs", help="실행 기록 목록")
    p_runs.set_defaults(func=cmd_runs)

    p_show = sub.add_parser("show", help="실행 기록 하나 보기")
    p_show.add_argument("run_id")
    p_show.set_defaults(func=cmd_show)

    p_trace = sub.add_parser("trace", help="trace.jsonl 그대로 보기")
    p_trace.add_argument("run_id")
    p_trace.set_defaults(func=cmd_trace)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
