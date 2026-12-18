"""OpenAI Responses API adapter (streaming) for 미리(MIRI).

Used with ``--model responses:<model-id>`` (for example ``responses:gpt-6.1-sol``).
Every call goes to ``$OPENAI_BASE_URL/responses`` (default
``https://api.openai.com/v1``) with ``"stream": true`` and reads the SSE stream
to the ``response.completed`` event. Chat Completions is not used.

The API key is read from ``$OPENAI_API_KEY`` when a request is made. It is never
stored on the model, written into a trace/report or put into an error message.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Iterator

import httpx
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

DEFAULT_BASE_URL = "https://api.openai.com/v1"


class ResponsesAPIError(RuntimeError):
    """The Responses API answered with an HTTP error, a failed response or no stream."""


# ------------------------------------------------------------------ conversion
def _text_of(content: Any) -> str:
    """Flatten LangChain message content (str or a list of content blocks) to text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") in {"text", "input_text", "output_text"} and "text" in block:
                    parts.append(str(block["text"]))
        return "".join(parts)
    return str(content)


def convert_messages(messages: list[BaseMessage]) -> tuple[str | None, list[dict[str, Any]]]:
    """LangChain messages → (instructions, Responses API input items)."""
    instructions: list[str] = []
    items: list[dict[str, Any]] = []
    for m in messages:
        if isinstance(m, SystemMessage):
            text = _text_of(m.content).strip()
            if text:
                instructions.append(text)
        elif isinstance(m, AIMessage):
            text = _text_of(m.content)
            if text.strip():
                items.append({"role": "assistant", "content": text})
            for tc in m.tool_calls or []:
                items.append({
                    "type": "function_call",
                    "call_id": tc.get("id") or f"call_{len(items)}",
                    "name": tc["name"],
                    "arguments": json.dumps(tc.get("args") or {}, ensure_ascii=False),
                })
        elif isinstance(m, ToolMessage):
            items.append({
                "type": "function_call_output",
                "call_id": m.tool_call_id,
                "output": _text_of(m.content),
            })
        else:
            role = {"human": "user", "ai": "assistant", "system": "developer"}.get(m.type, "user")
            items.append({"role": role, "content": _text_of(m.content)})
    return ("\n\n".join(instructions) or None), items


def convert_tools(tools: list[Any]) -> list[dict[str, Any]]:
    """LangChain tools → Responses API function tool definitions."""
    converted: list[dict[str, Any]] = []
    for t in tools:
        if isinstance(t, dict):
            if t.get("type") == "function" and isinstance(t.get("function"), dict):
                fn = t["function"]
                converted.append({
                    "type": "function",
                    "name": fn.get("name"),
                    "description": fn.get("description", ""),
                    "parameters": fn.get("parameters") or {"type": "object", "properties": {}},
                })
            elif t.get("type") == "function" and "name" in t:
                converted.append(dict(t))
            continue
        from langchain_core.utils.function_calling import convert_to_openai_tool

        spec = convert_to_openai_tool(t)
        fn = spec.get("function", spec) if isinstance(spec, dict) else {}
        converted.append({
            "type": "function",
            "name": fn.get("name"),
            "description": fn.get("description", ""),
            "parameters": fn.get("parameters") or {"type": "object", "properties": {}},
        })
    return converted


def _sse_events(resp: httpx.Response) -> Iterator[dict[str, Any]]:
    for line in resp.iter_lines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            continue
        try:
            yield json.loads(data)
        except json.JSONDecodeError:
            continue


# ----------------------------------------------------------------------- model
class ResponsesChatModel(BaseChatModel):
    """A LangChain chat model backed by POST {base_url}/responses with stream=True."""

    model: str = "gpt-6.1-sol"
    base_url: str | None = None
    timeout: float = 240.0
    tools: list[dict[str, Any]] = []
    on_response: Any = None  # optional callback(dict) recording one call in the run trace

    @property
    def _llm_type(self) -> str:
        return "miri-openai-responses"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ResponsesChatModel":  # noqa: ANN401
        return self.model_copy(update={"tools": convert_tools(list(tools))})

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise ResponsesAPIError("OPENAI_API_KEY 환경변수가 비어 있습니다.")
        base = (self.base_url or os.environ.get("OPENAI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        url = f"{base}/responses"

        instructions, input_items = convert_messages(messages)
        payload: dict[str, Any] = {"model": self.model, "input": input_items, "stream": True}
        if instructions:
            payload["instructions"] = instructions
        if self.tools:
            payload["tools"] = self.tools

        started = time.monotonic()
        streamed_text: list[str] = []
        final: dict[str, Any] | None = None
        with httpx.Client(timeout=httpx.Timeout(self.timeout, connect=20.0)) as client:
            with client.stream("POST", url, headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
            }, json=payload) as resp:
                if resp.status_code >= 400:
                    body = resp.read().decode("utf-8", "replace")[:600]
                    raise ResponsesAPIError(f"Responses API HTTP {resp.status_code}: {body}")
                for ev in _sse_events(resp):
                    kind = ev.get("type")
                    if kind == "response.output_text.delta":
                        streamed_text.append(ev.get("delta", ""))
                    elif kind == "response.completed":
                        final = ev.get("response") or {}
                    elif kind == "response.failed":
                        raise ResponsesAPIError(
                            f"Responses API failed: {(ev.get('response') or {}).get('error')}")
                    elif kind == "error":
                        raise ResponsesAPIError(f"Responses API stream error: {ev.get('message') or ev}")
        latency_ms = int((time.monotonic() - started) * 1000)

        text = ""
        tool_calls: list[dict[str, Any]] = []
        usage: dict[str, Any] = {}
        if final is not None:
            for item in final.get("output") or []:
                if item.get("type") == "message":
                    for part in item.get("content") or []:
                        if part.get("type") in {"output_text", "text"}:
                            text += part.get("text", "")
                elif item.get("type") == "function_call":
                    raw_args = item.get("arguments") or "{}"
                    try:
                        args = json.loads(raw_args)
                    except json.JSONDecodeError:
                        args = {"_raw_arguments": raw_args}
                    tool_calls.append({
                        "name": item.get("name"),
                        "args": args,
                        "id": item.get("call_id") or item.get("id"),
                        "type": "tool_call",
                    })
            usage = final.get("usage") or {}
        else:
            text = "".join(streamed_text)

        message = AIMessage(
            content=text,
            tool_calls=tool_calls,
            response_metadata={
                "model_name": (final or {}).get("model") or self.model,
                "response_id": (final or {}).get("id"),
                "status": (final or {}).get("status"),
                "streamed": True,
                "finish_reason": "tool_calls" if tool_calls else "stop",
            },
            usage_metadata={
                "input_tokens": int(usage.get("input_tokens") or 0),
                "output_tokens": int(usage.get("output_tokens") or 0),
                "total_tokens": int(usage.get("total_tokens") or 0),
            } if usage else None,
        )
        if self.on_response:
            self.on_response({
                "model": (final or {}).get("model") or self.model,
                "response_id": (final or {}).get("id"),
                "streamed": True,
                "latency_ms": latency_ms,
                "input_tokens": int(usage.get("input_tokens") or 0),
                "output_tokens": int(usage.get("output_tokens") or 0),
                "total_tokens": int(usage.get("total_tokens") or 0),
                "tool_calls": [tc["name"] for tc in tool_calls],
                "text_chars": len(text),
            })
        return ChatResult(generations=[ChatGeneration(message=message)])
