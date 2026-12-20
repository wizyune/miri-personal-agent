"""Deep Agents workspace: memory file, skill files, and their trace entry."""
from __future__ import annotations

import json
import re

from miri.agent import MEMORY_SOURCES, SKILL_SOURCES, workspace_files
from miri.runner import run_event


def test_workspace_has_memory_and_skill_files():
    files = workspace_files()
    assert MEMORY_SOURCES[0] in files
    skills = [p for p in files if p.startswith("/skills/") and p.endswith("/SKILL.md")]
    assert len(skills) == 3
    for path in skills:
        text = files[path]
        assert re.match(r"^---\nname: [a-z0-9-]+\ndescription: .+\n---\n", text), path
    assert SKILL_SOURCES == ["/skills/"]


def test_workspace_has_no_contact_details():
    blob = "\n".join(workspace_files().values())
    assert not re.search(r"01[0-9][-\s]?\d{3,4}[-\s]?\d{4}", blob)
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", blob)


def test_run_records_the_loaded_memory_and_skills(tmp_path):
    r = run_event("E1", run_id="TW", runs_dir=tmp_path / "runs")
    trace = [json.loads(line) for line in r.trace_path.read_text(encoding="utf-8").splitlines()]
    ws = [e for e in trace if e["kind"] == "workspace"]
    assert ws and ws[0]["memory"] == MEMORY_SOURCES and ws[0]["skills"] == SKILL_SOURCES
    assert any(p.startswith("/skills/") for p in ws[0]["files"])
