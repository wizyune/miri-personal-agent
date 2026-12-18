"""미리(MIRI) — data store: postings with revisions, events, archive, profile.

Everything is read from plain JSON under ``data/`` so a judge can open the same
files the agent read. No network access is used anywhere in this project.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def now_iso() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class Revision:
    rev: int
    at: str
    deadline: str
    body: str

    @property
    def deadline_dt(self) -> datetime:
        return parse_dt(self.deadline)

    @property
    def body_hash(self) -> str:
        return sha256(self.body)


@dataclass(frozen=True)
class Posting:
    id: str
    title: str
    source: str
    canonical_url: str
    fingerprint: str
    posted_at: str
    revisions: tuple[Revision, ...]
    requirements: tuple[dict[str, Any], ...] = ()

    @property
    def current(self) -> Revision:
        return self.revisions[-1]

    @property
    def previous(self) -> Revision | None:
        return self.revisions[-2] if len(self.revisions) > 1 else None

    def deadline_dt(self) -> datetime:
        return self.current.deadline_dt

    def header(self) -> str:
        cur = self.current
        return (
            f"[{self.id}] {self.title}\n"
            f"- 주최: {self.source}\n"
            f"- 접수 마감: {cur.deadline}\n"
            f"- 원문 주소: {self.canonical_url}\n"
            f"- 리비전: rev {cur.rev} (본문 sha256 {cur.body_hash})\n"
        )


class Store:
    def __init__(self, data_dir: Path | str = DATA_DIR) -> None:
        self.dir = Path(data_dir)
        postings_raw = json.loads((self.dir / "postings.json").read_text(encoding="utf-8"))
        req_raw = json.loads((self.dir / "requirements.json").read_text(encoding="utf-8"))
        self.events_raw = json.loads((self.dir / "events.json").read_text(encoding="utf-8"))["events"]
        self._postings: dict[str, Posting] = {}
        for pid, raw in postings_raw.items():
            revisions = tuple(
                Revision(
                    rev=r["rev"],
                    at=r["at"],
                    deadline=r["deadline"],
                    body=r["body"].replace("\\.", "."),
                )
                for r in raw["revisions"]
            )
            self._postings[pid] = Posting(
                id=pid,
                title=raw["title"],
                source=raw["source"],
                canonical_url=raw["canonical_url"],
                fingerprint=raw["fingerprint"],
                posted_at=raw["posted_at"],
                revisions=revisions,
                requirements=tuple(req_raw["postings"].get(pid, ())),
            )

    # ---------------------------------------------------------------- postings
    def posting(self, posting_id: str) -> Posting:
        if posting_id not in self._postings:
            raise KeyError(f"unknown posting: {posting_id}")
        return self._postings[posting_id]

    def all_postings(self) -> list[Posting]:
        return list(self._postings.values())

    # ------------------------------------------------------------------ events
    def events(self) -> list[dict[str, Any]]:
        return list(self.events_raw)

    def event(self, event_id: str) -> dict[str, Any]:
        for ev in self.events_raw:
            if ev["id"] == event_id:
                return ev
        raise KeyError(f"unknown event: {event_id}")

    # ---------------------------------------------------------------- profiles
    def profile(self, path: Path | str | None = None) -> dict[str, Any]:
        p = Path(path) if path else self.dir / "profile.json"
        if not p.is_absolute():
            p = (self.dir / p) if (self.dir / p).exists() else p
        return json.loads(Path(p).read_text(encoding="utf-8"))

    def archive(self) -> dict[str, Any]:
        return json.loads((self.dir / "archive.json").read_text(encoding="utf-8"))


def load_archive(path: Path | str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_archive(path: Path | str, archive: dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(archive, ensure_ascii=False, indent=2), encoding="utf-8")


def alert_age_hours(alert_at: str, now: datetime) -> float:
    return (now - parse_dt(alert_at)).total_seconds() / 3600.0


def days_left(deadline: datetime, now: datetime) -> float:
    return (deadline - now).total_seconds() / 3600.0


def in_quiet_hours(now: datetime, quiet: list[str]) -> bool:
    """True when ``now`` falls inside the quiet window, e.g. ["22:00", "08:00"]."""
    if not quiet or len(quiet) != 2:
        return False
    start_h, start_m = (int(x) for x in quiet[0].split(":"))
    end_h, end_m = (int(x) for x in quiet[1].split(":"))
    minutes = now.hour * 60 + now.minute
    start = start_h * 60 + start_m
    end = end_h * 60 + end_m
    if start <= end:
        return start <= minutes < end
    return minutes >= start or minutes < end


def hours_until_next_window(now: datetime, quiet: list[str]) -> float:
    """Hours until the quiet window ends (next morning)."""
    if not quiet or len(quiet) != 2:
        return 0.0
    end_h, end_m = (int(x) for x in quiet[1].split(":"))
    end = now.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    if end <= now:
        end = end + timedelta(days=1)
    return (end - now).total_seconds() / 3600.0
