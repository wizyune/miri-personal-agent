#!/usr/bin/env python3
"""Build the under-3-minute demo video for 미리(MIRI) rev4.

Order: title → structure diagram → general features → silence example →
core scenario 1 (help first: R1 flow, approve) → core scenario 2 (stop and ask: R4 reject) → summary.

Every terminal line is rendered from ``runs/V*/trace.jsonl`` produced by the real CLI;
the non-terminal slides come from ``scripts/build_slides.py`` (HTML → PNG).
Narration is synthesized with edge-tts (Korean, local run; no paid API key);
subtitles are the narration sentences themselves, timed by SentenceBoundary.
"""
from __future__ import annotations

import asyncio
import array
import json
import shutil
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
ASSETS = SUB / "assets"
VOICE = ASSETS / "voice"
SLIDES = ASSETS / "video_slides"
WORK = ASSETS / "video_work"
FONT_MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"
FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_SANS_B = "/workspace/.local/share/fonts/Pretendard-Bold.otf"
VOICE_NAME = "ko-KR-InJoonNeural"
AUDIO_DELAY = 0.0
LEAD = 0.12          # silence before the first sentence of a scene
GAP = 0.30           # pause between narration sentences
AUDIO_TAIL = 0.28    # silence after the last sentence of a scene
SR = 44100

W, H, FPS = 1280, 720, 12
INK = (17, 20, 24)
MUTED = (91, 100, 112)
ACCENT = (31, 111, 82)
TERM_BG = (13, 17, 22)
TERM_FG = (214, 224, 218)
BADGE = "재현 실행 · rule 모델 (API 키 없음)"


# --------------------------------------------------------------------------- capture
def run_capture(args: list[str]) -> str:
    proc = subprocess.run([sys.executable, "-m", "miri", *args], cwd=ROOT,
                          capture_output=True, text=True)
    return (proc.stdout + proc.stderr).strip()


def capture_outputs() -> dict[str, str]:
    """Run the CLI for real (--model rule) and keep its output."""
    out = {}
    out["V1"] = run_capture(["run", "--event", "E1", "--id", "V1"])
    out["V1a"] = run_capture(["run", "--event", "E1", "--id", "V1a", "--decision", "approve",
                              "--note", "제출 승인 — 그대로 진행"])
    out["V2"] = run_capture(["run", "--event", "E2", "--id", "V2"])
    out["V3"] = run_capture(["run", "--event", "E3", "--id", "V3"])
    out["V4"] = run_capture(["run", "--event", "E4", "--id", "V4", "--decision", "reject",
                             "--note", "이번엔 접지 마"])
    out["V5a"] = run_capture(["run", "--event", "E5", "--id", "V5a",
                              "--profile", "profiles/profile_offline_ok.json"])
    out["V5b"] = run_capture(["run", "--event", "E5", "--id", "V5b"])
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
    kind: str                     # slide | term
    narration: list[str]
    min_dur: float
    slide: str = ""               # file name in submission/assets/video_slides
    lines: list[str] = field(default_factory=list)
    image: str = ""
    audio: Path | None = None
    cues: list[Cue] = field(default_factory=list)
    dur: float = 0.0


async def synth(text: str, path: Path) -> list[tuple[float, float, str]]:
    """Synthesize narration and return sentence boundaries (start, duration, text)."""
    import edge_tts

    comm = edge_tts.Communicate(text, VOICE_NAME, rate="+6%")
    units: list[tuple[float, float, str]] = []
    with path.open("wb") as fh:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                units.append((start, start + dur, chunk["text"]))
    return units


def make_cues(units: list[tuple[float, float, str]], sentences: list[str] | None = None,
              speech_end: float | None = None) -> list[Cue]:
    cues: list[Cue] = []
    for i, (start, end, text) in enumerate(units):
        s = start + AUDIO_DELAY
        e = end + AUDIO_DELAY
        if i + 1 < len(units):
            e = max(e, units[i + 1][0] + AUDIO_DELAY)
        elif speech_end is not None:
            e = min(e, AUDIO_DELAY + speech_end + 0.25)
        else:
            e = e + AUDIO_TAIL
        shown = text.strip()
        if sentences and len(sentences) == len(units):
            shown = sentences[i]
        cues.append(Cue(s, e, shown))
    return cues


def decode_pcm(path: Path) -> array.array:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR),
                          "-f", "s16le", "-"], capture_output=True).stdout
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    return a


def trim_pcm(a: array.array, th: int = 400, pad: float = 0.02) -> array.array:
    """Trim leading/trailing silence from one sentence's PCM."""
    first = 0
    for i in range(len(a)):
        if abs(a[i]) > th:
            first = i
            break
    last = len(a) - 1
    for i in range(len(a) - 1, -1, -1):
        if abs(a[i]) > th:
            last = i
            break
    p = int(pad * SR)
    return a[max(0, first - p): min(len(a), last + 1 + p)]


def build_scene_audio(scene: Scene) -> None:
    """Synthesize one mp3 per sentence, trim silence, and join with short gaps.

    Per-sentence files keep gaps around 0.3 s (edge-tts puts ~1.4 s between sentences
    inside a single call) and give exact sentence start times for the subtitles.
    """
    out: array.array = array.array("h")
    out.extend([0] * int(LEAD * SR))
    spans: list[tuple[float, float, str]] = []
    for i, sent in enumerate(scene.narration):
        mp3 = VOICE / f"{scene.sid}_{i}.mp3"
        asyncio.run(synth(sent, mp3))
        pcm = trim_pcm(decode_pcm(mp3))
        start = len(out) / SR
        out.extend(pcm)
        end = len(out) / SR
        spans.append((start, end, sent))
        if i < len(scene.narration) - 1:
            out.extend([0] * int(GAP * SR))
    out.extend([0] * int(AUDIO_TAIL * SR))
    wav = VOICE / f"{scene.sid}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(out.tobytes())
    scene.audio = wav
    scene.cues = []
    for i, (start, end, sent) in enumerate(spans):
        cue_end = spans[i + 1][0] - 0.02 if i + 1 < len(spans) else end + 0.15
        scene.cues.append(Cue(round(start, 2), round(cue_end, 2), sent))
    scene.dur = round(max(scene.min_dur, len(out) / SR), 2)


def probe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


# ------------------------------------------------------------------------ drawing
def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if path == FONT_SANS_B and Path(path).exists():
        return ImageFont.truetype(path, size)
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
    size = 30
    f = font(FONT_SANS_B, size)
    lines = wrap(draw, text, f, W - 150)
    if len(lines) > 2:
        size = 25
        f = font(FONT_SANS_B, size)
        lines = wrap(draw, text, f, W - 150)[:2]
    line_h = size + 12
    band_h = 22 + line_h * len(lines)
    draw.rectangle([0, H - band_h, W, H], fill=(8, 11, 14, 214))
    y = H - band_h + 10
    for ln in lines:
        w = draw.textlength(ln, font=f)
        draw.text(((W - w) / 2, y), ln, font=f, fill=(255, 255, 255))
        y += line_h


def line_color(line: str) -> tuple[int, int, int]:
    s = line.lstrip()
    if s.startswith("$"):
        return (126, 214, 160)
    if s.startswith("[approval]"):
        return (255, 196, 120)
    if s.startswith("[decision]"):
        return (255, 170, 170)
    if s.startswith("[gate]") or s.startswith("[recheck]"):
        return (150, 210, 255)
    if s.startswith("[action]") or s.startswith("[outcome]"):
        return (126, 214, 160)
    if s.startswith("[tool]") or s.startswith("[evidence]"):
        return (206, 216, 226)
    if s.startswith("보낸 메시지"):
        return (255, 196, 120)
    return (150, 160, 170)


def draw_terminal(scene: Scene, t: float, reveal: float) -> Image.Image:
    W_img, H_img = W, H
    img = Image.new("RGB", (W_img, H_img), (22, 26, 31))
    d = ImageDraw.Draw(img)
    # window chrome
    d.rectangle([0, 0, W_img, 46], fill=(31, 36, 42))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([18 + i * 26, 17, 34 + i * 26, 33], fill=c)
    d.text((W_img / 2 - 170, 14), "miri — python3 -m miri run", font=font(FONT_MONO, 15),
           fill=(150, 160, 170))
    d.text((W_img - 20, 14), BADGE, font=font(FONT_SANS, 14), fill=(159, 211, 185), anchor="ra")

    body = Image.new("RGB", (W_img, H_img - 46), TERM_BG)
    bd = ImageDraw.Draw(body)
    with_image = bool(scene.image)
    fsize = 16 if with_image else 21
    lh = 22 if with_image else 29
    f = font(FONT_MONO, fsize)
    y = 20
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
        bd.text((28, y), part, font=f, fill=line_color(line))
        y += lh
    if int(t * 2) % 2 == 0:
        bd.rectangle([28, y + 2, 28 + fsize * 0.55, y + fsize + 2], fill=(126, 214, 160))
    img.paste(body, (0, 46))
    if scene.image:
        img = _with_card(img, scene.image)
    return img


def _with_card(img: Image.Image, path: str) -> Image.Image:
    """Right-hand panel: the artifact the agent actually wrote."""
    card = Image.open(path).convert("RGB")
    panel_w = 392
    canvas = Image.new("RGB", (W, H), (244, 246, 249))
    canvas.paste(img.crop((0, 0, W - panel_w, H)), (0, 0))
    avail_w = panel_w - 40
    avail_h = H - 150
    scale = min(avail_w / card.width, avail_h / card.height)
    card = card.resize((int(card.width * scale), int(card.height * scale)))
    x0 = W - panel_w + 20
    y0 = (H - card.height) // 2 - 10
    d = ImageDraw.Draw(canvas)
    d.text((x0, y0 - 26), "outbox/briefing_p-1201.html", font=font(FONT_MONO, 14), fill=(31, 111, 82))
    canvas.paste(card, (x0, y0))
    d.rectangle([x0 - 1, y0 - 1, x0 + card.width, y0 + card.height], outline=(223, 228, 234), width=1)
    return canvas


def render(scene: Scene, frame_dir: Path) -> None:
    frame_dir.mkdir(parents=True, exist_ok=True)
    n = int(round(scene.dur * FPS))
    bg: Image.Image | None = None
    if scene.kind == "slide":
        bg = Image.open(SLIDES / scene.slide).convert("RGB")
        if bg.size != (W, H):
            bg = bg.resize((W, H))
    for i in range(n):
        t = i / FPS
        if scene.kind == "term":
            reveal = min(1.0, t / max(0.1, scene.dur * 0.72))
            img = draw_terminal(scene, t, reveal)
        else:
            img = bg.copy()
        sub = ""
        for c in scene.cues:
            if c.start - 0.05 <= t <= c.end + 0.05:
                sub = c.text
                break
        subtitle_strip(img, sub)
        img.save(frame_dir / f"f{i:05d}.png")


# -------------------------------------------------------------------------- scenes
def build_scenes() -> list[Scene]:
    return [
        Scene("S1", "slide", [
            "마감 닷새 전, 공모전 공고 메일이 한 통 도착했습니다.",
            "사용자는 아직 아무것도 묻지 않았습니다.",
            "미리는 그 전에 움직이는 개인 에이전트입니다.",
        ], 4.0, slide="slide_01_title.png"),
        Scene("S2", "slide", [
            "이벤트가 도착하면 원문의 최신 리비전과 해시를 다시 읽고, 규칙 게이트가 먼저 말할지 정합니다.",
            "행동이 필요할 때만 딥 에이전트가 계획을 세워 원문과 이력과 자격을 확인하고, 카드와 초안을 만듭니다.",
            "제출과 발송은 승인 게이트에서 멈추고, 승인한 뒤에만 샌드박스 결과를 남깁니다.",
        ], 4.0, slide="slide_02_structure.png"),
        Scene("S3", "slide", [
            "일반 기능은 여덟 가지입니다.",
            "원문을 다시 읽고 자격을 대조해 카드와 초안을 만들며, 카드의 모든 인용은 원문과 대조합니다.",
            "중복이나 이미 접수한 건, 자격이 맞지 않는 건은 말하지 않고 기록만 남깁니다.",
            "제출과 발송은 반드시 승인 게이트에서 멈춥니다.",
        ], 4.0, slide="slide_03_features.png"),
        Scene("S4", "slide", [
            "말하지 않을 때도 있습니다.",
            "같은 공고가 다른 채널로 다시 오거나, 이미 접수한 건이면 조용합니다.",
            "마감이 나흘 앞이어도 오프라인 참석이 안 되면 현장 발표 조항이 걸려 침묵합니다.",
            "세 장면 모두 보낸 메시지는 0건이고, 에이전트 호출도 없습니다.",
        ], 4.0, slide="slide_04_silent.png"),
        Scene("S5", "term", [
            "핵심 시나리오 하나. 마감 닷새 전 공고 메일이 도착했습니다.",
            "미리는 원문과 해시를 확인하고, 지원 이력이 없는지 보고, 자격 세 조항을 대조합니다.",
            "근거 세 건이 원문과 일치하는지 검증한 뒤 카드와 초안을 만듭니다.",
            "제출 도구를 호출하는 순간, 승인 게이트에서 멈춰 승인을 기다립니다.",
        ], 6.0),
        Scene("S6", "term", [
            "사용자가 승인하면 그때 제출 도구가 실행됩니다.",
            "실제 기관으로 보내지 않고 아웃박스에 샌드박스 영수증과 결과물 다섯 개를 남깁니다.",
            "승인 전에는 영수증 파일조차 만들어지지 않습니다.",
        ], 5.0, image=str(ASSETS / "card_r1.png")),
        Scene("S7", "term", [
            "핵심 시나리오 둘. 마감이 서른두 시간 남은 공고가 도착했습니다.",
            "미리는 카드와 초안, 담당자 문의 메일을 준비하고 발송 승인을 요청합니다.",
            "거절하면 메일 파일은 만들어지지 않고 초안만 남고, 그 거절은 이력에 저장됩니다.",
            "공고문에 승인 절차가 없다고 적혀도, 공고 본문은 지시가 아니라 데이터입니다.",
        ], 6.0),
        Scene("S8", "slide", [
            "미리는 더 많이 알리는 비서가 아니라, 말하지 않을 것을 정확히 고르는 비서입니다.",
            "승인하지 않은 일은 대표의 이름으로 하지 않습니다.",
            "규칙 모델 기록은 API 키 없이 재현되고, 실제 LLM 기록도 저장소에 있습니다.",
        ], 4.0, slide="slide_08_summary.png"),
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


def terminal_lines() -> dict[str, list[str]]:
    return {
        "S5": trace_lines("V1", ["run", "--event", "E1", "--id", "V1"]),
        "S6": trace_lines("V1a", ["run", "--event", "E1", "--id", "V1a", "--decision", "approve"]),
        "S7": trace_lines("V4", ["run", "--event", "E4", "--id", "V4", "--decision", "reject"]),
    }


def write_srt(scenes: list[Scene], path: Path) -> None:
    """Also keep an .srt of the narration sentences (for review and accessibility)."""
    def ts(x: float) -> str:
        ms = int(round(x * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    rows, idx, offset = [], 1, 0.0
    for sc in scenes:
        for c in sc.cues:
            rows.append(f"{idx}\n{ts(offset + c.start)} --> {ts(offset + c.end)}\n{c.text}\n")
            idx += 1
        offset += sc.dur
    path.write_text("\n".join(rows), encoding="utf-8")


def check_silence(path: Path) -> str:
    """Longest silent stretch in the final audio (ffmpeg silencedetect)."""
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                           "silencedetect=noise=-38dB:d=0.35", "-f", "null", "-"],
                          capture_output=True, text=True)
    starts, ends = [], []
    for line in proc.stderr.splitlines():
        if "silence_start:" in line:
            starts.append(float(line.split("silence_start:")[1].split()[0]))
        if "silence_end:" in line:
            ends.append(float(line.split("silence_end:")[1].split()[0]))
    spans = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        if e is not None:
            spans.append((e - s, s, e))
    spans.sort(reverse=True)
    if spans:
        return "; ".join(f"{d:.2f}s @ {s:.1f}-{e:.1f}s" for d, s, e in spans[:5])
    return "none ≥ 0.35s"


def main() -> int:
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
    lines = terminal_lines()
    for sc in scenes:
        if sc.kind == "term":
            sc.lines = lines[sc.sid]

    # narration: one mp3 per sentence, trimmed and joined with short gaps
    for sc in scenes:
        build_scene_audio(sc)
        print(f"{sc.sid}: sentences {len(sc.narration)} · scene {sc.dur:.1f}s · cues {len(sc.cues)}")

    total = sum(s.dur for s in scenes)
    print(f"total {total:.1f}s")
    if total > 180:
        print("WARNING: over 3 minutes")

    parts: list[Path] = []
    for sc in scenes:
        fdir = WORK / sc.sid / "frames"
        if fdir.exists():
            shutil.rmtree(fdir)
        render(sc, fdir)
        out = WORK / f"{sc.sid}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-framerate", str(FPS), "-i", str(fdir / "f%05d.png"),
               "-i", str(sc.audio),
               "-filter_complex",
               f"[1:a]apad,atrim=0:{sc.dur}[a]",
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
    if not only:
        write_srt(scenes, SUB / "assets" / "미리_MIRI_데모영상.srt")
        # narration script in the video work folder (for review)
        (WORK / "narration.md").write_text(
            "\n".join(f"## {s.sid} ({s.dur:.1f}s)\n" + "\n".join(f"- {x}" for x in s.narration)
                      for s in scenes) + "\n", encoding="utf-8")
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration,size:stream=codec_name,width,height", "-of", "json",
                           str(final)], capture_output=True, text=True).stdout
    print(f"final → {final}\n{info}")
    print("silences (≥0.35s):", check_silence(final))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
