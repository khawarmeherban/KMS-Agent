import random

from pydantic import BaseModel, Field

from agents.tools.tool import Tool


class DiceArgs(BaseModel):
    sides: int = Field(gt=0, description="How many sides the die has, such as 6 or 20")


def roll_dice(args: DiceArgs) -> str:
    return str(random.randint(1, args.sides))


dice_tool = Tool(
    name="roll_dice",
    description="Roll a die and return the random result. Use when asked to roll dice.",
    args=DiceArgs,
    execute=roll_dice,
)
