#!/usr/bin/env python3
"""Render the non-terminal video slides (1280x720) as PNGs from HTML.

Slides: 01 title, 02 structure, 03 general features, 04 silence, 08 summary.
The trace lines on the silence slide are read from runs/V2, V3, V5b — nothing is invented.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission" / "assets" / "video_slides"

CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { width: 1280px; height: 720px; overflow: hidden; color: #101828;
       font-family: "Pretendard", "Noto Sans CJK KR", sans-serif; word-break: keep-all; }
.slide { width: 1280px; height: 720px; padding: 40px 56px 108px; position: relative; background: #f4f6f8; }
.kicker { font-size: 15px; letter-spacing: .2em; color: #7fb59d; font-weight: 700; }
h1 { font-size: 42px; line-height: 1.25; margin: 0 0 6px; letter-spacing: -.5px; }
.lede { font-size: 19px; line-height: 1.55; color: #475467; margin: 0 0 20px; }
.row { display: flex; align-items: stretch; gap: 10px; margin-bottom: 10px; }
.cell { flex: 1; border: 1px solid #cfd8e0; border-radius: 10px; background: #fff; text-align: center;
        padding: 11px 12px; font-size: 15px; line-height: 1.4; min-width: 0; }
.cell b { display: block; font-size: 17px; color: #101828; margin-bottom: 2px; }
.cell small { display: block; font-size: 13.5px; color: #667085; line-height: 1.4; }
.cell.rule { background: #fdf1ea; border-color: #f0cdb9; }
.cell.agent { background: #eef6f2; border-color: #bcd9cb; }
.cell.gate { background: #10161c; border-color: #10161c; color: #fff; }
.cell.gate b, .cell.gate small { color: #e7efe9; }
.cell.mute { background: #eceff2; border-color: #dfe4ea; color: #5b6470; }
.cell.soft { background: #f8fafb; }
.arw { flex: 0 0 30px; display: flex; align-items: center; justify-content: center; color: #98a2ad; font-size: 22px; }
.branch { margin-left: 232px; }
.down { flex: 0 0 30px; display: flex; align-items: center; justify-content: center; color: #98a2ad; font-size: 16px; white-space: nowrap; }
.lane { flex: 1; border: 1.5px dashed #bcd9cb; border-radius: 12px; padding: 10px 12px 12px; margin-bottom: 0; }
.lane-hd { font-size: 13px; font-weight: 700; color: #1f6f52; letter-spacing: .06em; margin: 0 0 8px 2px; }
.lane .row:last-child { margin-bottom: 0; }
.mem { margin: 8px 0 0 !important; }

/* title */
.dark { background: #10161c; color: #fff; padding: 56px 72px 108px; display: flex; flex-direction: column; justify-content: center; }
.dark h1 { font-size: 104px; margin: 22px 0 8px; letter-spacing: -3px; line-height: 1; }
.dark h1 span { font-size: 36px; color: #7fb59d; letter-spacing: 0; margin-left: 12px; }
.dark .sub { font-size: 34px; line-height: 1.45; color: #dbe6df; letter-spacing: -.4px; }
.pills { display: flex; gap: 12px; margin-top: 34px; }
.pill { border: 1.5px solid #3b5c4f; color: #bfe0d0; border-radius: 999px; padding: 8px 22px; font-size: 19px; font-weight: 600; }
.dark .foot { position: absolute; left: 72px; bottom: 118px; font-size: 15px; color: #8e9ba3; }

/* features */
.grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.tile { background: #fff; border: 1px solid #dfe4ea; border-radius: 12px; padding: 14px 16px 12px; min-height: 154px; }
.tile .no { font-size: 13px; font-weight: 700; color: #1f6f52; letter-spacing: .06em; }
.tile h3 { font-size: 20px; margin: 4px 0 6px; letter-spacing: -.2px; }
.tile p { font-size: 14.5px; line-height: 1.5; color: #475467; margin: 0; }
.strip { margin-top: 14px; display: flex; gap: 12px; align-items: center; font-size: 15px; color: #475467; }
.strip b { color: #1f6f52; }

/* silence cards */
.cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.scard { background: #fff; border: 1px solid #dfe4ea; border-radius: 12px; padding: 16px 18px; min-height: 330px; display: flex; flex-direction: column; }
.scard .tag { align-self: flex-start; background: #f1f3f6; color: #5b6470; border-radius: 999px; padding: 3px 12px; font-size: 13px; font-weight: 700; }
.scard h3 { font-size: 22px; margin: 8px 0 4px; }
.scard .mono { font-size: 13px; color: #1f6f52; font-family: "Noto Sans Mono CJK KR", monospace; margin-bottom: 8px; }
.scard p { font-size: 14.5px; line-height: 1.5; color: #475467; margin: 0 0 10px; }
.mini { background: #10161c; color: #d7e2db; border-radius: 8px; padding: 10px 12px; font-family: "Noto Sans Mono CJK KR", monospace;
        font-size: 12.5px; line-height: 1.5; white-space: pre-wrap; word-break: break-all; margin-top: auto; }
.mini .g { color: #9fd3b9; }
.mini .w { color: #ffc478; }

/* summary */
.summary { background: #f6f8f9; padding-left: 70px; }
.summary .bar { position: absolute; left: 0; top: 0; width: 14px; height: 720px; background: #1f6f52; }
.summary h1 { font-size: 66px; margin: 0 0 6px; letter-spacing: -1.5px; }
.summary .sub { font-size: 28px; color: #344054; margin: 0 0 26px; }
.points { font-size: 24px; line-height: 1.5; color: #1d2939; }
.points div { margin-bottom: 12px; }
.points span { color: #1f6f52; font-weight: 800; margin-right: 12px; }
.summary .foot { position: absolute; left: 70px; bottom: 112px; font-size: 16px; color: #667085; font-family: "Noto Sans Mono CJK KR", monospace; }
"""


def _load_gate(run: str) -> dict:
    for line in (ROOT / "runs" / run / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["kind"] == "gate":
            return e
    raise KeyError(run)


def _load_recheck(run: str) -> dict:
    for line in (ROOT / "runs" / run / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e["kind"] == "recheck":
            return e
    raise KeyError(run)


def slides() -> dict[str, str]:
    s = {}

    s["slide_01_title"] = f"""
    <div class="slide dark">
      <div class="kicker">2026 LANGCHAIN PERSONAL AGENT HACKATHON</div>
      <h1>미리<span>MIRI</span></h1>
      <div class="sub">묻기 전에 기회를 챙기고,<br>승인 없이는 대신하지 않는 개인 에이전트</div>
      <div class="pills"><div class="pill">선제적 탐색</div><div class="pill">근거 검증</div><div class="pill">승인 게이트</div></div>
      <div class="foot">팀 극림 · LangChain Deep Agents 0.7.49</div>
    </div>"""

    s["slide_02_structure"] = f"""
    <div class="slide">
      <h1>서비스 구조</h1>
      <p class="lede">규칙 게이트가 먼저 말할지 정하고, 행동이 필요할 때만 Deep Agents가 준비한다. 제출과 발송은 승인 게이트에서 멈춘다.</p>
      <div class="row">
        <div class="cell"><b>이벤트 수신</b><small>메일 · 뉴스레터 · 폴더 감시</small></div>
        <div class="arw">→</div>
        <div class="cell"><b>원본 재확인</b><small>지금 rev · sha256 · 마감</small></div>
        <div class="arw">→</div>
        <div class="cell rule"><b>규칙 게이트</b><small>policy.gate_event · 말할지 먼저 결정</small></div>
      </div>
      <div class="row branch">
        <div class="down">↓</div>
        <div class="cell mute"><b>침묵 · 보류</b><small>기록만 남기고 종료 (LLM 호출 0회) — 중복 · 이미 접수 · 거절 · 자격 미달 · 조용한 시간</small></div>
      </div>
      <div class="row branch" style="align-items:stretch">
        <div class="down">↓ act</div>
        <div class="lane">
          <div class="lane-hd">DEEP AGENTS · create_deep_agent(model, tools, memory, skills, middleware, interrupt_on, checkpointer)</div>
          <div class="row">
            <div class="cell agent" style="flex:.72"><b>계획</b><small>write_todos</small></div>
            <div class="arw">→</div>
            <div class="cell agent" style="flex:1.45"><b>읽기 도구 5</b><small>read_posting · list_postings · read_profile · check_archive · check_eligibility</small></div>
            <div class="arw">→</div>
            <div class="cell agent" style="flex:1.05"><b>작성 도구 2</b><small>write_briefing_card (인용 검증) · write_draft</small></div>
          </div>
          <div class="row mem">
            <div class="cell soft"><b>메모리</b><small>/memory/AGENTS.md · 시스템 프롬프트에 항상 로드</small></div>
            <div class="cell soft"><b>스킬 3종</b><small>/skills/*/SKILL.md · 필요할 때 read_file로 읽음</small></div>
          </div>
        </div>
      </div>
      <div class="row">
        <div class="cell gate" style="flex:1.2"><b>승인 게이트</b><small>interrupt_on: submit_application · send_message</small></div>
        <div class="arw">→</div>
        <div class="cell"><b>사용자 결정</b><small>approve · reject (거절은 이력에 저장)</small></div>
        <div class="arw">→</div>
        <div class="cell"><b>결과물</b><small>outbox 카드 · 초안 · 영수증 · trace.jsonl · report.md</small></div>
      </div>
    </div>"""

    tiles = [
        ("01", "원본 재확인", "이벤트가 오면 요약이 아니라 지금 리비전과 해시를 다시 읽는다."),
        ("02", "자격 대조", "조항을 프로필과 하나씩 비교해 PASS · FAIL · UNKNOWN과 원문 인용을 남긴다."),
        ("03", "브리핑 카드", "마감 · 자격 통과 수 · 목표 연결 · 다음 행동을 한 장의 HTML 카드로 만든다."),
        ("04", "신청서 초안", "문제 정의 · 해결 방식 · 실행 계획 · 자금 계획 · 근거 · 확인 항목 6절로 쓴다."),
        ("05", "근거 검증", "카드의 인용문이 원문에 없으면 EVIDENCE_REJECTED로 카드 생성을 거부한다."),
        ("06", "침묵과 보류", "중복 · 이미 접수 · 거절 · 자격 미달 · 조용한 시간에는 말하지 않고 기록만 남긴다."),
        ("07", "개인화", "목표 · 선호 · 이력 · 메모리를 판단에 넣는다. 프로필 한 줄이 행동을 바꾼다."),
        ("08", "승인 게이트", "제출과 발송 두 도구는 승인 전에 실행되지 않는다. 거절하면 파일도 만들지 않는다."),
    ]
    s["slide_03_features"] = f"""
    <div class="slide">
      <h1>일반 기능</h1>
      <p class="lede">공고 확인 업무를 여덟 가지 기능으로 나눠 처리한다. 각 기능은 도구 또는 규칙으로 구현되어 있고, 실행마다 기록이 남는다.</p>
      <div class="grid">
        {''.join(f'<div class="tile"><div class="no">{no}</div><h3>{h}</h3><p>{body}</p></div>' for no, h, body in tiles)}
      </div>
      <div class="strip"><span><b>에이전트 도구 9종</b> 읽기 5 · 작성 2 · 승인 필요 2</span><span><b>메모리 1</b> /memory/AGENTS.md</span><span><b>스킬 3종</b> 카드 · 초안 · 문의 메일</span></div>
    </div>"""

    g2, g3, g5 = _load_gate("V2"), _load_gate("V3"), _load_gate("V5b")
    r3 = _load_recheck("V3")
    s["slide_04_silent"] = f"""
    <div class="slide">
      <h1>말하지 않을 때</h1>
      <p class="lede">규칙 게이트는 모델을 부르기 전에 끝난다. 아래 세 장면은 모두 보낸 메시지 0건, LLM 호출 0회다.</p>
      <div class="cols">
        <div class="scard">
          <span class="tag">중복</span>
          <h3>다른 채널, 같은 공고</h3>
          <div class="mono">silent / duplicate</div>
          <p>뉴스레터에 같은 공고가 다른 제목으로 다시 왔다. 23시간 전 아침 브리핑에서 이미 알린 건이다.</p>
          <div class="mini"><span class="g">[gate]</span> {html.escape(g2['action'])} / {html.escape(g2['reason_code'])}
{html.escape(g2['reason'])}</div>
        </div>
        <div class="scard">
          <span class="tag">정정</span>
          <h3>마감이 연장됐지만</h3>
          <div class="mono">silent / already_submitted</div>
          <p>rev 1에서 rev 2로 바뀌고 마감이 12-15에서 12-31로 늘었다. 그러나 12-10에 이미 접수한 건이다.</p>
          <div class="mini"><span class="g">[recheck]</span> rev {r3['rev_before']} → rev {r3['rev_now']} · sha256 {html.escape(r3['body_sha256'])}
<span class="g">[gate]</span> {html.escape(g3['action'])} / {html.escape(g3['reason_code'])}
{html.escape(" ".join(g3.get('evidence') or []))}</div>
        </div>
        <div class="scard">
          <span class="tag">자격 미달</span>
          <h3>마감 4.3일 전이어도</h3>
          <div class="mono">silent / ineligible</div>
          <p>같은 이벤트라도 오프라인 참석이 불가능한 프로필에는 현장 발표 필수 조항이 FAIL이 된다.</p>
          <div class="mini"><span class="g">[gate]</span> {html.escape(g5['action'])} / {html.escape(g5['reason_code'])}
{html.escape(g5['reason'])}
<span class="w">{html.escape(" ".join(g5.get('evidence') or []))}</span></div>
        </div>
      </div>
      <div class="strip"><span><b>개인화</b> 같은 이벤트 E5에서 오프라인 참석이 가능한 프로필(R5a)은 카드와 초안을 준비하고, 불가능한 프로필(R5b)은 침묵한다.</span></div>
    </div>"""

    s["slide_08_summary"] = f"""
    <div class="slide summary">
      <div class="bar"></div>
      <h1>미리 MIRI</h1>
      <div class="sub">더 많이 알리는 비서가 아니라, 말하지 않을 것을 정확히 고르는 비서</div>
      <div class="points">
        <div><span>1</span>원문을 다시 읽고 근거로 판단한다</div>
        <div><span>2</span>말할 가치가 있을 때만 준비하고 말한다</div>
        <div><span>3</span>승인하지 않은 일은 대표의 이름으로 하지 않는다</div>
      </div>
      <div class="foot">재현: python3 -m miri demo　·　실제 LLM 실행 기록 L1~L4 수록　·　팀 극림</div>
    </div>"""

    return s


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pages = slides()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        for name, body in pages.items():
            doc = f"<!doctype html><html lang='ko'><meta charset='utf-8'><style>{CSS}</style>{body}</html>"
            page.set_content(doc, wait_until="load")
            page.wait_for_timeout(120)
            out = OUT / f"{name}.png"
            page.screenshot(path=str(out))
            print(f"{out.name}: {out.stat().st_size} bytes")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
