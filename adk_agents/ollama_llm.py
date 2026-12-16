"""Google ADK model adapter that talks to a local Ollama server."""

import json
import re
from typing import Any, AsyncGenerator

from google.adk.models.base_llm import BaseLlm, LlmCapabilities
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def _lowercase_types(value: Any) -> Any:
    """Convert genai schema type names (STRING) to JSON-schema names (string)."""
    if isinstance(value, dict):
        return {
            key: item.lower() if key == "type" and isinstance(item, str) else _lowercase_types(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_lowercase_types(item) for item in value]
    return value


def _tool_specs(llm_request: LlmRequest) -> list[dict[str, Any]]:
    specs = []
    for tool in llm_request.config.tools or []:
        for declaration in tool.function_declarations or []:
            if declaration.parameters_json_schema:
                parameters = declaration.parameters_json_schema
            elif declaration.parameters:
                parameters = _lowercase_types(
                    declaration.parameters.model_dump(mode="json", exclude_none=True)
                )
            else:
                parameters = {"type": "object", "properties": {}}
            specs.append(
                {
                    "type": "function",
                    "function": {
                        "name": declaration.name,
                        "description": declaration.description or "",
                        "parameters": parameters,
                    },
                }
            )
    return specs


def _system_text(llm_request: LlmRequest) -> str:
    instruction = llm_request.config.system_instruction
    if instruction is None:
        return ""
    if isinstance(instruction, str):
        return instruction
    parts = getattr(instruction, "parts", None) or []
    return "\n".join(part.text for part in parts if getattr(part, "text", None))


def to_ollama_messages(llm_request: LlmRequest) -> list[dict[str, Any]]:
    """Translate ADK conversation contents into Ollama chat messages."""
    messages: list[dict[str, Any]] = []
    system = _system_text(llm_request)
    if system:
        messages.append({"role": "system", "content": system})

    for content in llm_request.contents:
        texts: list[str] = []
        calls: list[dict[str, Any]] = []
        results: list[dict[str, Any]] = []
        for part in content.parts or []:
            if part.function_call:
                calls.append(
                    {
                        "function": {
                            "name": part.function_call.name,
                            "arguments": dict(part.function_call.args or {}),
                        }
                    }
                )
            elif part.function_response:
                results.append(
                    {
                        "role": "tool",
                        "tool_name": part.function_response.name,
                        "content": json.dumps(part.function_response.response, default=str),
                    }
                )
            elif part.text and not part.thought:
                texts.append(part.text)
        if texts or calls:
            message: dict[str, Any] = {
                "role": "assistant" if content.role == "model" else "user",
                "content": "\n".join(texts),
            }
            if calls:
                message["tool_calls"] = calls
            messages.append(message)
        messages.extend(results)
    return messages


_TEXT_CALL_RE = re.compile(r"^\s*(?:`{3}(?:json)?\s*)?(?:(\w+)\s*\(\s*(\{.*\})\s*\)|(\{.*\}))\s*(?:`{3})?\s*$", re.S)


def _text_tool_call(content: str | None) -> dict[str, Any] | None:
    """Small models sometimes print a tool call as text; recover it as a real call."""
    match = _TEXT_CALL_RE.match(content or "")
    if not match:
        return None
    try:
        if match.group(1):
            return {"name": match.group(1), "args": json.loads(match.group(2))}
        data = json.loads(match.group(3))
    except ValueError:
        return None
    name = data.get("name")
    args = data.get("parameters", data.get("arguments", {}))
    if isinstance(name, str) and isinstance(args, dict):
        return {"name": name, "args": args}
    return None


def to_llm_response(response: Any) -> LlmResponse:
    """Translate an Ollama chat response into an ADK LlmResponse."""
    message = response.message
    parts: list[types.Part] = []
    text_call = None if message.tool_calls else _text_tool_call(message.content)
    if text_call:
        parts.append(types.Part(function_call=types.FunctionCall(**text_call)))
    elif message.content:
        parts.append(types.Part(text=message.content))
    for call in message.tool_calls or []:
        parts.append(
            types.Part(
                function_call=types.FunctionCall(
                    name=call.function.name,
                    args=dict(call.function.arguments or {}),
                )
            )
        )
    prompt_tokens = getattr(response, "prompt_eval_count", None) or 0
    output_tokens = getattr(response, "eval_count", None) or 0
    return LlmResponse(
        content=types.Content(role="model", parts=parts),
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=prompt_tokens,
            candidates_token_count=output_tokens,
            total_token_count=prompt_tokens + output_tokens,
        ),
        turn_complete=True,
    )


class OllamaLlm(BaseLlm):
    """Use any tool-capable Ollama model as the brain of an ADK agent."""

    base_url: str = "http://localhost:11434"
    temperature: float = 0.0
    # Smaller context and capped output keep CPU inference fast; keep_alive avoids reloading the model.
    num_ctx: int = 3072
    num_predict: int = 512
    keep_alive: str = "30m"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"ollama/.*"]

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=False)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        from ollama import AsyncClient

        client = AsyncClient(host=self.base_url)
        try:
            response = await client.chat(
                model=self.model.removeprefix("ollama/"),
                messages=to_ollama_messages(llm_request),
                tools=_tool_specs(llm_request) or None,
                options={
                    "temperature": self.temperature,
                    "num_ctx": self.num_ctx,
                    "num_predict": self.num_predict,
                },
                keep_alive=self.keep_alive,
            )
        except Exception as error:
            yield LlmResponse(
                error_code="OLLAMA_ERROR",
                error_message=f"Ollama request failed at {self.base_url}: {error}",
            )
            return
        yield to_llm_response(response)
