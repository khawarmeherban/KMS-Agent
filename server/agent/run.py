from dotenv import load_dotenv
from google import genai

from agent.prompt import SYSTEM_PROMPT

MODEL = "gemini-3.5-flash-lite"

load_dotenv("../.env")  # puts GEMINI_API_KEY in the environment

# Reads the key from there. If the model is overloaded, try twice and then fail,
# so the page shows an error instead of waiting forever. The timeout is in ms.
client = genai.Client(
    http_options={"timeout": 30_000, "retry_options": {"attempts": 2}}
)


def run_agent(user_message: str) -> str:
    response = client.interactions.create(
        model=MODEL,
        system_instruction=SYSTEM_PROMPT,
        input=user_message,
        generation_config={"max_output_tokens": 16000},
        store=False,
    )

    usage = response.usage
    print(
        f"[{response.status}, {usage.total_input_tokens} in, "
        f"{usage.total_thought_tokens} thinking, "
        f"{usage.total_output_tokens} out]",
        flush=True,
    )

    return response.output_text or ""
