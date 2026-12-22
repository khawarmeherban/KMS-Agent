import json
from typing import Any

from dotenv import load_dotenv
from google import genai

from agent.prompt import SYSTEM_PROMPT
from agent.tools import TOOLS, execute_tool

MODEL = "gemini-3.5-flash-lite"
MAX_AGENT_TURNS = 6

load_dotenv("../.env")  # puts GEMINI_API_KEY in the environment

# Reads the key from there. If the model is overloaded, try twice and then fail,
# so the page shows an error instead of waiting forever. The timeout is in ms.
client = genai.Client(
    http_options={"timeout": 30_000, "retry_options": {"attempts": 2}}
)


def run_agent(user_message: str) -> str:
    history = [
        {
            "type": "user_input",
            "content": [{"type": "text", "text": user_message}],
        }
    ]

    for _ in range(MAX_AGENT_TURNS):
        response = client.interactions.create(
            model=MODEL,
            system_instruction=SYSTEM_PROMPT,
            input=history,
            tools=TOOLS,
            generation_config={"max_output_tokens": 16000},
            store=False,
        )
        _log_usage(response)
        history.extend(step.model_dump() for step in response.steps)

        function_calls = [
            step for step in response.steps if step.type == "function_call"
        ]
        if not function_calls:
            return _format_response(response)

        for function_call in function_calls:
            try:
                result = execute_tool(
                    function_call.name, function_call.arguments or {}
                )
            except ValueError as error:
                result = {"error": str(error)}

            history.append(
                {
                    "type": "function_result",
                    "name": function_call.name,
                    "call_id": function_call.id,
                    "result": [
                        {"type": "text", "text": json.dumps(result)}
                    ],
                }
            )

    return (
        "I couldn't finish that request within the tool-use limit. "
        "Please try a simpler request."
    )


def _log_usage(response: Any) -> None:
    usage = response.usage
    if usage is None:
        return
    print(
        f"[{response.status}, {usage.total_input_tokens} in, "
        f"{usage.total_thought_tokens} thinking, "
        f"{usage.total_output_tokens} out]",
        flush=True,
    )


def _format_response(response: Any) -> str:
    answer = response.output_text or ""
    citations: list[tuple[str, str]] = []
    seen_urls: set[str] = set()

    for step in response.steps:
        if step.type != "model_output":
            continue
        for content in step.content or []:
            for annotation in content.annotations or []:
                if (
                    annotation.type == "url_citation"
                    and annotation.url
                    and annotation.url not in seen_urls
                ):
                    seen_urls.add(annotation.url)
                    citations.append(
                        (annotation.title or annotation.url, annotation.url)
                    )

    if citations:
        answer += "\n\nSources:\n" + "\n".join(
            f"- {title}: {url}" for title, url in citations
        )
    return answer
