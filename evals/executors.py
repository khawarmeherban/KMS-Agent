from agents.prompt import SYSTEM_PROMPT
from agents.run import MODEL
from google import genai
from pydantic import BaseModel, Field


class PathArgs(BaseModel):
    path: str = Field(description="The path of the file or folder")


class WriteFileArgs(BaseModel):
    path: str = Field(description="The path of the file to write")
    content: str = Field(description="The text to put in the file")


class RunCommandArgs(BaseModel):
    command: str = Field(description="The shell command to run")


# Mocked tools: the model sees their names, descriptions and arguments, but
# nothing ever runs. We only check which ones it asks for.
TOOL_DEFINITIONS: dict[str, tuple[str, type[BaseModel]]] = {
    "read_file": ("Read the contents of a file", PathArgs),
    "write_file": ("Write text to a file, creating it if needed", WriteFileArgs),
    "list_files": ("List the files and folders in a folder", PathArgs),
    "delete_file": ("Delete a file", PathArgs),
    "run_command": ("Run a shell command and return its output", RunCommandArgs),
}

client = genai.Client(
    http_options={"timeout": 30_000, "retry_options": {"attempts": 2}}
)


# One message in, one answer out: which tools did the model ask for?
def single_turn_with_mocks(data: dict) -> dict:
    tools = []
    for name in data["tools"]:
        description, args = TOOL_DEFINITIONS[name]
        tools.append(
            {
                "type": "function",
                "name": name,
                "description": description,
                "parameters": args.model_json_schema(),
            }
        )

    config = data.get("config", {})
    response = client.interactions.create(
        model=config.get("model", MODEL),
        system_instruction=SYSTEM_PROMPT,
        input=data["prompt"],
        tools=tools,
        generation_config={"temperature": config.get("temperature", 1.0)},
        store=False,
    )

    calls = [step for step in response.steps if step.type == "function_call"]
    return {
        "tool_calls": [
            {"name": call.name, "arguments": call.arguments} for call in calls
        ],
        "tool_names": [call.name for call in calls],
        "selected_any": bool(calls),
    }
