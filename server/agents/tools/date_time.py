from datetime import datetime

from pydantic import BaseModel

from agents.tools.tool import Tool


class NoArgs(BaseModel):
    pass


def get_date_time(_: NoArgs) -> str:
    # Local time with the weekday and UTC offset, e.g.
    # "Wednesday, 2026-12-16T15:04:05+05:00". We add the weekday because
    # models are bad at working it out from a date.
    now = datetime.now().astimezone()
    return f"{now:%A}, {now.isoformat(timespec='seconds')}"


date_time_tool = Tool(
    name="get_date_time",
    description="Get the current date and time",
    args=NoArgs,
    execute=get_date_time,
)
