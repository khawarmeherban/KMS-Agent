import json
from typing import Any, Iterator

from dotenv import load_dotenv
from google import genai

from agent.prompt import SYSTEM_PROMPT
from agent.tools import TOOLS, execute_tool

MODEL = "gemini-3.5-flash-lite"
MAX_AGENT_TURNS = 6
TOOL_STATUS = {
    "calculate": "Calculating...",
    "get_current_datetime": "Checking the date and time...",
}

load_dotenv("../.env")  # puts GEMINI_API_KEY in the environment

# Avoid retrying a stalled streaming request before the first token.
client = genai.Client(
    http_options={"timeout": 15_000, "retry_options": {"attempts": 1}}
)


def run_agent(user_message: str) -> str:
    return "".join(
        event["text"]
        for event in stream_agent(user_message)
        if event["type"] == "token"
    )


def stream_agent(user_message: str) -> Iterator[dict[str, str]]:
    history = [
        {
            "type": "user_input",
            "content": [{"type": "text", "text": user_message}],
        }
    ]

    for _ in range(MAX_AGENT_TURNS):
        steps: list[dict[str, Any]] = []
        argument_deltas: dict[int, str] = {}
        stream = client.interactions.create(
            model=MODEL,
            system_instruction=SYSTEM_PROMPT,
            input=history,
            tools=TOOLS,
            generation_config={
                "max_output_tokens": 1024,
                "thinking_level": "minimal",
            },
            store=False,
            stream=True,
        )

        for event in stream:
            if event.event_type == "step.start":
                _ensure_step_index(steps, event.index)
                step = event.step.model_dump(exclude_none=True)
                steps[event.index] = step
                if step["type"] == "function_call":
                    status = TOOL_STATUS.get(
                        step["name"], f"Using {step['name']}..."
                    )
                    yield {"type": "status", "text": status}
                elif step["type"] == "google_search_call":
                    yield {"type": "status", "text": "Searching the web..."}

            elif event.event_type == "step.delta":
                _ensure_step_index(steps, event.index)
                step = steps[event.index]
                delta = event.delta.model_dump(exclude_none=True)
                delta_type = delta["type"]

                if delta_type == "text":
                    text = delta["text"]
                    _append_model_text(step, text)
                    yield {"type": "token", "text": text}
                elif delta_type == "arguments_delta":
                    argument_deltas[event.index] = (
                        argument_deltas.get(event.index, "")
                        + delta.get("arguments", "")
                    )
                elif delta_type == "thought_signature":
                    step["signature"] = (
                        step.get("signature", "") + delta.get("signature", "")
                    )
                elif delta_type == "thought_summary":
                    step.setdefault("summary", []).append(delta["content"])
                elif delta_type == "text_annotation_delta":
                    _append_annotations(step, delta.get("annotations", []))
                else:
                    _merge_step_delta(step, delta)

            elif event.event_type == "interaction.completed":
                _log_usage_values(
                    event.interaction.status, event.interaction.usage
                )

        function_calls = []
        for index, step in enumerate(steps):
            if index in argument_deltas:
                step["arguments"] = json.loads(argument_deltas[index])
            if step.get("type") == "function_call":
                function_calls.append(step)

        history.extend(steps)
        if not function_calls:
            citations = _format_citations(steps)
            if citations:
                yield {"type": "token", "text": citations}
            return

        for function_call in function_calls:
            try:
                result = execute_tool(
                    function_call["name"], function_call.get("arguments", {})
                )
            except ValueError as error:
                result = {"error": str(error)}

            history.append(
                {
                    "type": "function_result",
                    "name": function_call["name"],
                    "call_id": function_call["id"],
                    "result": [
                        {"type": "text", "text": json.dumps(result)}
                    ],
                }
            )

    yield {
        "type": "token",
        "text": (
            "I couldn't finish that request within the tool-use limit. "
            "Please try a simpler request."
        ),
    }


def _ensure_step_index(steps: list[dict[str, Any]], index: int) -> None:
    while len(steps) <= index:
        steps.append({})


def _append_model_text(step: dict[str, Any], text: str) -> None:
    content = step.setdefault("content", [])
    if content and content[-1].get("type") == "text":
        content[-1]["text"] = content[-1].get("text", "") + text
    else:
        content.append({"type": "text", "text": text})


def _append_annotations(step: dict[str, Any], annotations: list[dict[str, Any]]) -> None:
    content = step.setdefault("content", [])
    if not content or content[-1].get("type") != "text":
        content.append({"type": "text", "text": "", "annotations": annotations})
        return
    content[-1].setdefault("annotations", []).extend(annotations)


def _merge_step_delta(step: dict[str, Any], delta: dict[str, Any]) -> None:
    for key, value in delta.items():
        if key == "type":
            continue
        if isinstance(value, dict) and isinstance(step.get(key), dict):
            step[key].update(value)
        elif isinstance(value, list) and isinstance(step.get(key), list):
            step[key].extend(value)
        else:
            step[key] = value


def _format_citations(steps: list[dict[str, Any]]) -> str:
    citations: list[tuple[str, str]] = []
    seen_urls: set[str] = set()

    for step in steps:
        if step.get("type") != "model_output":
            continue
        for content in step.get("content", []):
            for annotation in content.get("annotations", []):
                url = annotation.get("url")
                if (
                    annotation.get("type") == "url_citation"
                    and url
                    and url not in seen_urls
                ):
                    seen_urls.add(url)
                    citations.append((annotation.get("title") or url, url))

    if not citations:
        return ""
    return "\n\nSources:\n" + "\n".join(
        f"- {title}: {url}" for title, url in citations
    )


def _log_usage_values(status: str, usage: Any) -> None:
    if usage is None:
        return
    print(
        f"[{status}, {usage.total_input_tokens} in, "
        f"{usage.total_thought_tokens} thinking, "
        f"{usage.total_output_tokens} out]",
        flush=True,
    )
