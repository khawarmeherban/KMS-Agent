import logging
from typing import Any

from lmnr import observe
from pydantic import ValidationError

from agents.tools import TOOLS

logger = logging.getLogger(__name__)

# The model asked for a tool. We look it up, check its arguments and run it.
# Whatever happens, the model gets text back, so it can tell the user.
@observe(span_type="TOOL")
def execute_tool(name: str, args: dict[str, Any]) -> str:
    tool = TOOLS.get(name)
    if tool is None:
        return f"Unknown tool: {name}"

    try:
        checked_args = tool.args.model_validate(args)
    except ValidationError as error:
        return f"Invalid arguments for {name}: {error}"

    try:
        return str(tool.execute(checked_args))
    except Exception as error:
        logger.exception("Tool %s failed", name)
        return f"Error running {name}: {error}"
