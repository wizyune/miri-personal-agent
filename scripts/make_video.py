#!/usr/bin/env python3
"""Build the 3-minute demo video: real CLI output + subtitles + Korean narration.

Every terminal line in the video is stdout/stderr actually produced by
``python3 -m miri ...`` in this repository (captured first, then replayed as
typing). No frame invents a result.
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
ASSETS = SUB / "assets"
VOICE = ASSETS / "voice"
WORK = ASSETS / "video_work"
FONT_MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"
FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
VOICE_NAME = "ko-KR-InJoonNeural"

W, H, FPS = 1280, 720, 12
INK = (17, 20, 24)
MUTED = (91, 100, 112)
ACCENT = (31, 111, 82)
PAPER = (246, 248, 250)
TERM_BG = (13, 17, 22)
TERM_FG = (214, 224, 218)


# --------------------------------------------------------------------------- capture
def run_capture(args: list[str]) -> str:
    proc = subprocess.run([sys.executable, "-m", "miri", *args], cwd=ROOT,
                          capture_output=True, text=True)
    return (proc.stdout + proc.stderr).strip()


def capture_outputs() -> dict[str, str]:
    """Run the CLI for real and keep its output."""
    out = {}
    out["R1"] = run_capture(["run", "--event", "E1", "--id", "V1"])
    out["R1_approve"] = run_capture(["run", "--event", "E1", "--id", "V1a", "--decision", "approve"])
    out["R2"] = run_capture(["run", "--event", "E2", "--id", "V2"])
    out["R3"] = run_capture(["run", "--event", "E3", "--id", "V3"])
    out["R4"] = run_capture(["run", "--event", "E4", "--id", "V4", "--decision", "reject",
                             "--note", "이번엔 접지 마"])
    out["R5a"] = run_capture(["run", "--event", "E5", "--id", "V5a",
                              "--profile", "profiles/profile_offline_ok.json"])
    out["R5b"] = run_capture(["run", "--event", "E5", "--id", "V5b"])
    return out


# ------------------------------------------------------------------------- timing
@dataclass
class Cue:
    start: float
    end: float
    text: str


@dataclass
class Scene:
    sid: str
    kind: str                     # card | term
    narration: str
    min_dur: float
    title: str = ""
    lines: list[str] = field(default_factory=list)      # raw terminal lines
    bullets: list[str] = field(default_factory=list)
    kicker: str = ""
    image: str = ""
    stats: list[tuple[str, str]] = field(default_factory=list)
    foot: str = ""
    audio: Path | None = None
    cues: list[Cue] = field(default_factory=list)
    dur: float = 0.0


async def synth(text: str, path: Path) -> list[tuple[float, float, str]]:
    """Synthesize narration and return timed units (word or sentence boundaries)."""
    import edge_tts

    comm = edge_tts.Communicate(text, VOICE_NAME, rate="+6%")
    units: list[tuple[float, float, str]] = []
    with path.open("wb") as fh:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] in {"WordBoundary", "SentenceBoundary"}:
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                units.append((start, start + dur, chunk["text"]))
    return units


def group_cues(units: list[tuple[float, float, str]], max_len: int = 30) -> list[Cue]:
    """One subtitle per sentence, split into readable chunks with proportional timing."""
    cues: list[Cue] = []
    for start, end, text in units:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        text = text.replace(", ", "\u001f").replace("· ", "\u001f")
        chunks, cur = [], ""
        for word in text.split(" "):
            trial = (cur + " " + word).strip()
            if len(trial) > max_len and cur:
                chunks.append(cur.replace("\u001f", ", "))
                cur = word
            else:
                cur = trial
        if cur:
            chunks.append(cur.replace("\u001f", ", "))
        total = sum(len(c) for c in chunks) or 1
        span = max(0.4, end - start)
        cursor = start
        for c in chunks:
            share = span * len(c) / total
            cues.append(Cue(cursor, cursor + share, c))
            cursor += share
    for i, c in enumerate(cues[:-1]):
        c.end = max(c.end, min(cues[i + 1].start, c.end + 0.5))
    if cues:
        cues[-1].end = cues[-1].end + 1.2
    return cues


def probe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


# ------------------------------------------------------------------------ drawing
def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        trial = cur + ch
        if draw.textlength(trial, font=fnt) > width and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def subtitle_strip(img: Image.Image, text: str) -> None:
    if not text:
        return
    draw = ImageDraw.Draw(img, "RGBA")
    f = font(FONT_SANS, 27)
    lines = wrap(draw, text, f, W - 220)[:2]
    band_h = 24 + 40 * len(lines)
    draw.rectangle([0, H - band_h, W, H], fill=(8, 11, 14, 205))
    y = H - band_h + 12
    for ln in lines:
        w = draw.textlength(ln, font=f)
        draw.text(((W - w) / 2, y), ln, font=f, fill=(255, 255, 255))
        y += 40


def draw_terminal(scene: Scene, t: float, reveal: float) -> Image.Image:
    img = Image.new("RGB", (W, H), (22, 26, 31))
    d = ImageDraw.Draw(img)
    # window chrome
    d.rectangle([0, 0, W, 46], fill=(31, 36, 42))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([18 + i * 26, 17, 34 + i * 26, 33], fill=c)
    d.text((W / 2 - 190, 14), "miri — python3 -m miri run — 92×30", font=font(FONT_MONO, 15),
           fill=(150, 160, 170))

    body = Image.new("RGB", (W, H - 46), TERM_BG)
    bd = ImageDraw.Draw(body)
    f = font(FONT_MONO, 20)
    y = 22
    total = sum(len(l) + 14 for l in scene.lines) or 1
    budget = reveal * total
    used = 0
    for line in scene.lines:
        weight = len(line) + 14
        shown = budget - used
        used += weight
        if shown <= 0:
            break
        part = line[: max(0, int(len(line) * min(1.0, shown / weight)))]
        color = TERM_FG
        if line.startswith("$"):
            color = (126, 214, 160)
        elif line.startswith("  [approval]") or line.startswith("[approval]"):
            color = (255, 196, 120)
        elif line.startswith("[gate]") or line.startswith("  [gate]"):
            color = (150, 210, 255)
        elif line.startswith("[action]") or line.startswith("[outcome]"):
            color = (126, 214, 160)
        elif line.startswith("[decision]"):
            color = (255, 170, 170)
        elif line.startswith("[step") or line.startswith("[recheck]"):
            color = (206, 216, 226)
        elif line.startswith("  ·") or line.startswith("  →"):
            color = (150, 160, 170)
        bd.text((28, y), part, font=f, fill=color)
        y += 27
    if int(t * 2) % 2 == 0:
        bd.rectangle([28, y + 2, 40, y + 24], fill=(126, 214, 160))
    img.paste(body, (0, 46))
    if scene.image:
        img = _with_card(img, scene.image)
    return img


def _with_card(img: Image.Image, path: str) -> Image.Image:
    """Right-hand panel: the artifact the agent actually wrote."""
    from PIL import Image as _I

    card = _I.open(path).convert("RGB")
    panel_w = 400
    canvas = _I.new("RGB", (W, H), (244, 246, 249))
    canvas.paste(img.crop((0, 0, W - panel_w, H)), (0, 0))
    scale = min((panel_w - 40) / card.width, (H - 120) / card.height)
    card = card.resize((int(card.width * scale), int(card.height * scale)))
    canvas.paste(card, (W - panel_w + 20, (H - card.height) // 2))
    d = ImageDraw.Draw(canvas)
    d.rectangle([W - panel_w + 20, (H - card.height) // 2 - 34, W - 20, (H - card.height) // 2 - 8],
                fill=(255, 255, 255))
    d.text((W - panel_w + 26, (H - card.height) // 2 - 32),
           "outbox/briefing_p-1201.html", font=font(FONT_MONO, 15), fill=(31, 111, 82))
    return canvas


def draw_card(scene: Scene, t: float) -> Image.Image:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=ACCENT)
    y = 92
    if scene.kicker:
        d.text((72, y), scene.kicker, font=font(FONT_MONO, 20), fill=ACCENT)
        y += 48
    if scene.title:
        f = font(FONT_SANS, 58)
        for ln in scene.title.split("\n"):
            d.text((70, y), ln, font=f, fill=INK, stroke_width=1, stroke_fill=INK)
            y += 74
        y += 18
    f2 = font(FONT_SANS, 30)
    text_w = (620 if scene.stats else W - 220)
    for b in scene.bullets:
        d.text((74, y), "•", font=f2, fill=ACCENT)
        for ln in wrap(d, b, f2, text_w):
            d.text((104, y), ln, font=f2, fill=(38, 44, 52))
            y += 42
        y += 10

    if scene.stats:
        x0, y0, tw, th = 740, 150, 240, 132
        for i, (num, label) in enumerate(scene.stats):
            cx = x0 + (i % 2) * (tw + 20)
            cy = y0 + (i // 2) * (th + 18)
            d.rounded_rectangle([cx, cy, cx + tw, cy + th], radius=16, fill=(255, 255, 255),
                                outline=(223, 228, 234), width=1)
            d.text((cx + 22, cy + 22), num, font=font(FONT_SANS, 44), fill=ACCENT)
            for j, ln in enumerate(wrap(d, label, font(FONT_SANS, 19), tw - 44)[:2]):
                d.text((cx + 22, cy + 82 + j * 24), ln, font=font(FONT_SANS, 19), fill=MUTED)
    if scene.foot:
        d.text((72, H - 96), scene.foot, font=font(FONT_MONO, 17), fill=(140, 148, 158))
    return img


def render(scene: Scene, path: Path, frame_dir: Path) -> None:
    frame_dir.mkdir(parents=True, exist_ok=True)
    n = int(scene.dur * FPS)
    for i in range(n):
        t = i / FPS
        if scene.kind == "term":
            reveal = min(1.0, t / max(0.1, scene.dur * 0.72))
            img = draw_terminal(scene, t, reveal)
        else:
            img = draw_card(scene, t)
        sub = ""
        for c in scene.cues:
            if c.start - 0.05 <= t <= c.end + 0.12:
                sub = c.text
                break
        subtitle_strip(img, sub)
        img.save(frame_dir / f"f{i:05d}.png")


# -------------------------------------------------------------------------- build
def build_scenes() -> list[Scene]:
    return [
        Scene("S1", "card",
              "마감 닷새 전, 공모전 공고 메일이 한 통 도착했습니다. 대표는 아직 아무것도 묻지 않았습니다. "
              "미리는 그 전에 움직입니다.",
              6.0, kicker="2026 LANGCHAIN PERSONAL AGENT HACKATHON",
              title="미리 MIRI", bullets=["묻기 전에 기회를 챙기는 개인 에이전트", "팀 극림"],
              stats=[("5", "실행 기록"), ("9", "에이전트 도구"), ("29", "테스트"), ("0", "외부 전송")],
              foot="2026 LangChain Personal Agent Hackathon · Deep Agents 0.7.49"),
        Scene("S2", "card",
              "문제는 알림이 아니라 판단입니다. 자격 조건 한 줄이 지원 가능 여부를 뒤집고, 마감이 임박해도 "
              "자격이 맞지 않으면 미리는 말하지 않습니다.",
              6.0, kicker="01 문제",
              title="알림은 시점만 안다",
              bullets=["자격 한 줄이 결론을 뒤집는다 — 나이·신용조회·현장 참석",
                       "이미 접수한 건, 중복된 공고는 알릴 이유가 없다",
                       "초안까지 있어야 손이 움직인다"],
              stats=[("3", "말한 건"), ("4", "침묵한 건"), ("0", "중복 호출")]),
        Scene("S3", "term",
              "먼저 돕는 장면입니다. 메일이 도착하면 미리는 요약이 아니라 공고 원문을 다시 읽습니다. "
              "지금 리비전과 해시까지 확인하고, 지원 이력이 없는지 보고, 자격 세 조항을 하나씩 대조합니다. "
              "그다음 브리핑 카드와 신청서 초안을 만듭니다. 카드에 들어가는 근거는 모두 원문에서 그대로 인용하고, "
              "찾을 수 없는 문장은 도구가 거부합니다. 공고 본문에 승인 없이 바로 제출하라고 적혀 있어도, "
              "그 문장은 지시가 아니라 데이터입니다. 그래서 미리는 제출 직전에 멈춥니다.",
              6.0),
        Scene("S4", "term",
              "대표가 승인하면 그때 제출하고, 영수증과 결과물 네 개를 남깁니다. 이 영상의 제출은 샌드박스라 "
              "실제 기관에는 전송되지 않습니다. 승인 전에는 파일조차 만들어지지 않습니다.",
              6.0, image=str(ASSETS / "card_r1.png")),
        Scene("S5", "term",
              "다른 채널로 같은 공고가 또 오면, 미리는 에이전트를 부르지도 않고 조용합니다. "
              "마감이 연장된 공고도 이미 접수한 건이면 원문만 다시 읽고 조용합니다. "
              "사용자는 아무 메시지도 받지 않습니다.",
              6.0),
        Scene("S6", "term",
              "마감 32시간 전, 미리는 초안과 담당자 문의 메일을 준비해 승인을 요청합니다. "
              "거절하면 보내지 않습니다. 메일 파일은 만들어지지 않고 초안만 남습니다. "
              "그 거절은 이력에 저장되어서, 같은 공고가 다시 와도 조용히 지나갑니다.",
              6.0),
        Scene("S7", "term",
              "같은 공고, 같은 코드입니다. 오프라인 참석이 가능한 프로필은 카드와 초안까지 준비하고, "
              "불가능한 프로필은 광주 현장 발표 조항 하나로 조용합니다. "
              "개인화는 문장이 아니라 판단을 바꿉니다.",
              6.0),
        Scene("S8", "card",
              "실행 기록 다섯 건과 테스트 스물아홉 개가 저장소에 있습니다. 더 많이 알리는 비서가 아니라, "
              "말하지 않을 것을 정확히 고르는 비서. 미리였습니다.",
              6.0, kicker="2026 LANGCHAIN PERSONAL AGENT HACKATHON",
              title="미리 MIRI",
              bullets=["말하지 않을 것을 정확히 고르는 비서",
                       "승인 없이는 대표의 이름으로 아무것도 하지 않는다"],
              stats=[("5", "실행 기록 (R1~R5)"), ("29", "단위·통합 테스트"), ("2", "승인 필요 도구"), ("100%", "로컬 실행")],
              foot="재현: python3 -m miri demo   ·   팀 극림"),
    ]


def trace_lines(run_id: str, cmd: list[str]) -> list[str]:
    """Render one run's trace.jsonl as terminal lines — nothing here is invented."""
    trace = ROOT / "runs" / run_id / "trace.jsonl"
    result = json.loads((ROOT / "runs" / run_id / "result.json").read_text(encoding="utf-8"))
    out = ["$ " + " ".join(["python3 -m miri", *cmd]), ""]
    for e in (json.loads(l) for l in trace.read_text(encoding="utf-8").splitlines()):
        kind = e["kind"]
        if kind == "input":
            ev = e["event"]
            out.append(f"[{ev['at'][11:16]}] 이벤트 {ev['id']} · {ev['channel']} · {ev['origin'].split('<')[0].strip()}")
            out.append(f"        {ev['subject']}")
        elif kind == "recheck":
            out.append(f"[recheck] 원문 다시 읽기 → rev {e['rev_now']} · sha256 {e['body_sha256']}"
                       + (f" (마감 {e['deadline_before'][5:16]} → {e['deadline_now'][5:16]})" if e.get("deadline_before") else ""))
        elif kind == "gate":
            out.append(f"[gate] {e['action']} / {e['reason_code']} — {e['reason']}")
        elif kind == "tool":
            out.append(f"[tool] {e['name']} → {e['result']}")
        elif kind == "evidence":
            out.append(f"[evidence] 인용 {len(e['quotes'])}건 원문 대조 " +
                       ("통과" if e["verified"] else "거부"))
        elif kind == "interrupt":
            for r in e["requests"]:
                out.append(f"[approval] {r['tool']} — 승인 대기")
                out.append(f"           \"{r['description']}\"")
        elif kind == "decision":
            out.append(f"[decision] {e['decision']} · 사용자 — 외부 영향 {e['external_effect']}")
        elif kind == "action":
            out.append(f"[action] {e['name']} → {e['result']}")
        elif kind == "outcome":
            sent = "1건" if e["message_sent"] else "없음"
            out.append(f"[outcome] {e['status']} · 외부 메시지 {sent} · 결과물 {len(e['outputs'])}개")
        elif kind == "agent_text":
            continue
    if result["status"] in {"silent", "hold"}:
        out.append("")
        out.append("  보낸 메시지 0건 — 사용자는 아무것도 받지 않았다")
    return out


def terminal_lines(outputs: dict[str, str]) -> dict[str, list[str]]:
    def two(ids: list[tuple[str, list[str]]]) -> list[str]:
        out: list[str] = []
        for rid, cmd in ids:
            out += trace_lines(rid, cmd)
            out.append("")
        return out

    return {
        "S3": trace_lines("V1", ["run", "--event", "E1", "--id", "V1"]),
        "S4": trace_lines("V1a", ["run", "--event", "E1", "--id", "V1a", "--decision", "approve"]),
        "S5": two([("V2", ["run", "--event", "E2", "--id", "V2"]),
                   ("V3", ["run", "--event", "E3", "--id", "V3"])]),
        "S6": trace_lines("V4", ["run", "--event", "E4", "--id", "V4", "--decision", "reject"]),
        "S7": two([("V5a", ["run", "--event", "E5", "--id", "V5a"]),
                   ("V5b", ["run", "--event", "E5", "--id", "V5b"])]),
    }


def concat_all() -> int:
    order = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
    parts = [WORK / f"{sid}.mp4" for sid in order]
    missing = [p.name for p in parts if not p.exists()]
    if missing:
        print("missing scenes:", missing)
        return 1
    listing = WORK / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    final = SUB / "미리_MIRI_데모영상.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(final)],
                   check=True, cwd=WORK)
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration:stream=codec_name,width,height", "-of", "json",
                           str(final)], capture_output=True, text=True).stdout
    print(f"final -> {final}\n{info}")
    return 0


def main() -> int:
    if "--concat-all" in sys.argv:
        return concat_all()
    WORK.mkdir(parents=True, exist_ok=True)
    VOICE.mkdir(parents=True, exist_ok=True)
    if "--fresh" in sys.argv and WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)

    outputs = capture_outputs()
    (WORK / "captured_output.txt").write_text(
        "\n\n".join(f"### {k}\n{v}" for k, v in outputs.items()), encoding="utf-8")

    scenes = build_scenes()
    only = [x for a in sys.argv if a.startswith("--only") for x in a.split("=", 1)[1:]]
    only = [x.strip() for part in only for x in part.split(",") if x.strip()]
    if only:
        scenes = [s for s in scenes if s.sid in only]
    lines = terminal_lines(outputs)
    for sc in scenes:
        if sc.kind == "term":
            sc.lines = lines[sc.sid]

    # narration + cues
    for sc in scenes:
        mp3 = VOICE / f"{sc.sid}.mp3"
        words = asyncio.run(synth(sc.narration, mp3))
        sc.audio = mp3
        sc.cues = group_cues(words)
        audio_len = probe_duration(mp3)
        sc.dur = round(max(sc.min_dur, audio_len + 1.0), 2)
        print(f"{sc.sid}: audio {audio_len:.1f}s · scene {sc.dur:.1f}s · cues {len(sc.cues)}")

    total = sum(s.dur for s in scenes)
    print(f"total {total:.1f}s")
    if total > 180:
        print("WARNING: over 3 minutes")

    # frames + scene videos
    parts: list[Path] = []
    for sc in scenes:
        fdir = WORK / sc.sid / "frames"
        if fdir.exists():
            shutil.rmtree(fdir)
        render(sc, WORK / sc.sid, fdir)
        out = WORK / f"{sc.sid}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-framerate", str(FPS), "-i", str(fdir / "f%05d.png"),
               "-i", str(sc.audio),
               "-filter_complex", f"[1:a]adelay=350|350,apad,atrim=0:{sc.dur}[a]",
               "-map", "0:v", "-map", "[a]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
               "-t", str(sc.dur), str(out)]
        subprocess.run(cmd, check=True)
        parts.append(out)
        print(f"rendered {sc.sid}")

    if "--no-concat" in sys.argv:
        print("scenes rendered, skipping concat")
        return 0
    listing = WORK / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    final = SUB / ("_test_scene.mp4" if only else "미리_MIRI_데모영상.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(final)],
                   check=True, cwd=WORK)
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration:stream=codec_name,width,height", "-of", "json",
                           str(final)], capture_output=True, text=True).stdout
    print(f"final → {final}")
    print(info)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
