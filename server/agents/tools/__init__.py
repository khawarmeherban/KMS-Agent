from agents.tools.date_time import date_time_tool
from agents.tools.dice import dice_tool
from agents.tools.tool import Tool

TOOLS: dict[str, Tool] = {tool.name: tool for tool in [date_time_tool, dice_tool]}

__all__ = ["TOOLS", "Tool"]
