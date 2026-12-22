import json
from typing import Any

from google import genai
from lmnr import observe

from agents.callbacks import AgentCallbacks
from agents.prompt import SYSTEM_PROMPT
from agents.tools import TOOLS
from agents.tools.execute_tool import execute_tool
from agents.tracing import initialize_laminar

MODEL = "gemini-3.5-flash-lite"
MAX_ROUNDS = 20
FALLBACK = "Sorry, I couldn't come up with an answer. Could you say it another way?"

initialize_laminar()

client = genai.Client(
    http_options={"timeout": 30_000, "retry_options": {"attempts": 2}}
)


@observe(name="agent.model_request", ignore_inputs=True)
def stream_model(
    steps: list[dict[str, Any]], callbacks: AgentCallbacks
) -> tuple[list[dict[str, Any]], str]:
    new_steps: dict[int, dict[str, Any]] = {}
    arguments: dict[int, str] = {}
    status = "failed"

    stream = client.interactions.create(
        model=MODEL,
        system_instruction=SYSTEM_PROMPT,
        input=steps,
        tools=[tool.definition() for tool in TOOLS.values()],
        generation_config={"max_output_tokens": 16000},
        store=False,
        stream=True,
    )

    for event in stream:
        match event.event_type:
            case "step.start":
                new_steps[event.index] = event.step.model_dump(
                    mode="json", exclude_none=True
                )
            case "step.delta":
                add_delta(
                    new_steps[event.index],
                    event.delta,
                    event.index,
                    arguments,
                    callbacks,
                )
            case "step.stop":
                if event.index in arguments:
                    new_steps[event.index]["arguments"] = json.loads(
                        arguments[event.index]
                    )
            case "interaction.completed":
                status = event.interaction.status
                usage = event.interaction.usage
                print(
                    f"[{status}, {usage.total_input_tokens} in, "
                    f"{usage.total_thought_tokens} thinking, "
                    f"{usage.total_output_tokens} out]",
                    flush=True,
                )
            case "error":
                raise RuntimeError(f"The model failed: {event.error.message}")

    return [new_steps[index] for index in sorted(new_steps)], status


def add_delta(
    step: dict[str, Any],
    delta: Any,
    index: int,
    arguments: dict[int, str],
    callbacks: AgentCallbacks,
) -> None:
    match delta.type:
        case "text":
            callbacks.on_token(delta.text)
            content = step.setdefault("content", [])
            if content and content[-1]["type"] == "text":
                content[-1]["text"] += delta.text
            else:
                content.append({"type": "text", "text": delta.text})
        case "arguments_delta":
            arguments[index] = arguments.get(index, "") + (delta.arguments or "")
        case "thought_signature":
            step["signature"] = step.get("signature", "") + (delta.signature or "")


@observe()
def run_agent(
    user_message: str, callbacks: AgentCallbacks | None = None
) -> str:
    callbacks = callbacks or AgentCallbacks()
    steps: list[dict[str, Any]] = [
        {
            "type": "user_input",
            "content": [{"type": "text", "text": user_message}],
        }
    ]
    answer = ""

    for _ in range(MAX_ROUNDS):
        new_steps, status = stream_model(steps, callbacks)
        steps += new_steps
        answer += "".join(
            part["text"]
            for step in new_steps
            if step["type"] == "model_output"
            for part in step.get("content", [])
            if part["type"] == "text"
        )

        calls = [step for step in new_steps if step["type"] == "function_call"]
        if status != "requires_action" or not calls:
            break

        for call in calls:
            callbacks.on_tool_call_start(call["name"], call["arguments"])
            result = execute_tool(call["name"], call["arguments"])
            print(
                f"  tool {call['name']}({call['arguments']}) -> {result}",
                flush=True,
            )
            callbacks.on_tool_call_end(call["name"], result)
            steps.append(
                {
                    "type": "function_result",
                    "call_id": call["id"],
                    "name": call["name"],
                    "result": result,
                }
            )
    else:
        stopped = (
            f"\n\n(I stopped after {MAX_ROUNDS} rounds of tools without finishing.)"
        )
        callbacks.on_token(stopped)
        answer += stopped

    if not answer:
        callbacks.on_token(FALLBACK)
        answer = FALLBACK

    callbacks.on_complete(answer)
    return answer
