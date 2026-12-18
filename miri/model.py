"""Model wiring.

* ``rule:<scenario>`` — a deterministic policy model used for the recorded runs.
  It drives the real Deep Agents graph (planning, filesystem, approval
  interrupt) but replaces the LLM's free-form judgement, so a judge can replay
  every run byte-for-byte without an API key.
* ``responses:<model>`` — a real LLM through the OpenAI Responses API with
  ``stream=true`` (:class:`miri.responses.ResponsesChatModel`). The endpoint is
  ``$OPENAI_BASE_URL`` (default ``https://api.openai.com/v1``) and the key is
  ``$OPENAI_API_KEY``. Example: ``--model responses:gpt-6.1-sol``.
* anything else — passed to ``init_chat_model`` (e.g. ``openai:gpt-4.1``,
  ``anthropic:claude-sonnet-4-5``). The tools, prompt, gates and approval flow
  are identical; only the text and the choice of tool calls come from the LLM.
"""
from __future__ import annotations

import uuid
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from . import compose
from .tools import RunContext


def _call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    return {"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:12]}"}


class RuleChatModel(BaseChatModel):
    """A deterministic stand-in for the LLM.

    Every step is derived from the run context and from what already happened in
    the conversation, so the same event always produces the same trajectory.
    """

    ctx: Any = None
    scenario: str = "submit"

    @property
    def _llm_type(self) -> str:
        return "miri-rule-policy"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "RuleChatModel":  # noqa: ANN401
        return self

    # ------------------------------------------------------------------ helpers
    def _called(self, messages: list[BaseMessage]) -> list[str]:
        names: list[str] = []
        for m in messages:
            if isinstance(m, AIMessage):
                for tc in m.tool_calls or []:
                    names.append(tc["name"])
        return names

    def _last_tool_text(self, messages: list[BaseMessage], name_hint: str = "") -> str:
        for m in reversed(messages):
            if isinstance(m, ToolMessage) and (not name_hint or name_hint in (m.name or "")):
                return m.content if isinstance(m.content, str) else str(m.content)
        return ""

    def _briefing_args(self) -> dict[str, Any]:
        ctx: RunContext = self.ctx
        b = compose.briefing(ctx.posting, ctx.gate, ctx.eligibility, ctx.profile, ctx.now, ctx.event)
        return {
            "posting_id": ctx.posting.id,
            "headline": b.headline,
            "why_now": b.why_now,
            "bullets": " | ".join(b.bullets),
            "next_action": b.next_action,
            "evidence": " | ".join(x for x in b.evidence if x),
        }

    def _final_text(self, messages: list[BaseMessage]) -> str:
        ctx: RunContext = self.ctx
        action_note = ""
        rejected = any(
            isinstance(m, ToolMessage) and isinstance(m.content, str) and "reject" in m.content.lower()
            for m in messages
        )
        if self.scenario == "submit":
            if rejected:
                action_note = "제출은 승인되지 않았다. 초안만 outbox에 남기고 아무것도 보내지 않았다."
            else:
                action_note = "제출 승인을 받아 샌드박스 영수증을 남겼다(실제 기관 전송은 없다)."
        else:
            if rejected:
                action_note = "문의 메일 발송은 거절되었다. 초안만 남기고 발송하지 않았다."
            else:
                action_note = "문의 메일 승인을 받아 outbox에 .eml로 남겼다(실제 발송은 없다)."
        return (
            f"{ctx.posting.title} — 판단 {ctx.gate.action}/{ctx.gate.reason_code}. {ctx.gate.reason}\n"
            f"브리핑 카드: {ctx.card_path or '없음'}\n초안: {ctx.draft_path or '없음'}\n{action_note}"
        )

    def _todo_list(self) -> list[dict[str, str]]:
        return [
            {"content": "공고 원문 다시 읽기", "status": "in_progress"},
            {"content": "지원·알림 이력 확인", "status": "pending"},
            {"content": "자격 조항 대조", "status": "pending"},
            {"content": "브리핑 카드 작성", "status": "pending"},
            {"content": "신청서 초안 작성", "status": "pending"},
            {"content": "외부 행동 승인 요청", "status": "pending"},
        ]

    # ------------------------------------------------------------------- model
    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        ctx: RunContext = self.ctx
        called = self._called(messages)
        pid = ctx.posting.id

        def emit(**tool_call: Any) -> ChatResult:
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="", tool_calls=[tool_call]))])

        if "write_todos" not in called:
            return emit(**_call("write_todos", {"todos": self._todo_list()}))
        if "read_posting" not in called:
            return emit(**_call("read_posting", {"posting_id": pid}))
        if "check_archive" not in called:
            return emit(**_call("check_archive", {"posting_id": pid}))
        if "check_eligibility" not in called:
            return emit(**_call("check_eligibility", {"posting_id": pid}))
        if "write_briefing_card" not in called:
            return emit(**_call("write_briefing_card", self._briefing_args()))
        if "write_draft" not in called:
            return emit(**_call("write_draft", {"posting_id": pid, "content_md": ""}))

        draft_path = ""
        for line in self._last_tool_text(messages, "write_draft").splitlines():
            if line.startswith("DRAFT_PATH:"):
                draft_path = line.split(":", 1)[1].strip()

        if self.scenario == "submit" and "submit_application" not in called:
            return emit(**_call("submit_application", {"posting_id": pid, "draft_path": draft_path}))
        if self.scenario == "ask_send" and "send_message" not in called:
            subject, body = compose.inquiry_email(ctx.posting, ctx.profile)
            to = "support@example.org"
            for line in ctx.posting.current.body.splitlines():
                if "(" in line and "@" in line:
                    to = line.split("(")[-1].split(")")[0].strip()
            return emit(**_call("send_message", {"to": to, "subject": subject, "body": body}))

        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._final_text(messages)))])


def build_model(spec: str, ctx: RunContext, scenario: str) -> BaseChatModel:
    if spec.startswith("rule"):
        return RuleChatModel(ctx=ctx, scenario=scenario)
    if spec.startswith("responses:"):
        from .responses import ResponsesChatModel

        model_name = spec.split(":", 1)[1].strip()
        if not model_name:
            raise ValueError("모델 이름이 필요합니다: --model responses:<model>")
        return ResponsesChatModel(
            model=model_name,
            on_response=lambda meta: ctx.trace.add("llm", spec=spec, **meta),
        )
    from langchain.chat_models import init_chat_model

    return init_chat_model(spec)
