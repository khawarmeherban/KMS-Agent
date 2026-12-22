import ast
import math
import operator
from datetime import datetime
from typing import Any


FUNCTION_TOOLS = [
    {
        "type": "function",
        "name": "get_current_datetime",
        "description": "Get the current date and time in the server's local timezone.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "type": "function",
        "name": "calculate",
        "description": "Evaluate a basic arithmetic expression.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": (
                        "Arithmetic using numbers, parentheses, +, -, *, /, //, %, and **."
                    ),
                },
            },
            "required": ["expression"],
        },
    },
]

TOOLS = [*FUNCTION_TOOLS, {"type": "google_search"}]

_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_MAX_EXPRESSION_LENGTH = 128
_MAX_RESULT_MAGNITUDE = 1e100


def get_current_datetime() -> dict[str, str]:
    """Return the current local date and time with its UTC offset."""
    return {"datetime": datetime.now().astimezone().isoformat(timespec="seconds")}


def calculate(expression: str) -> dict[str, Any]:
    """Safely evaluate a bounded arithmetic expression without executing code."""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Provide a non-empty arithmetic expression.")
    if len(expression) > _MAX_EXPRESSION_LENGTH:
        raise ValueError("The expression is too long.")

    try:
        tree = ast.parse(expression, mode="eval")
        result = _evaluate_node(tree.body, depth=0)
    except (ArithmeticError, OverflowError, SyntaxError, ValueError) as error:
        if isinstance(error, ValueError) and str(error).startswith("Invalid"):
            raise
        raise ValueError("That expression is invalid or cannot be calculated.") from error

    return {"expression": expression, "result": result}


def _evaluate_node(node: ast.AST, depth: int) -> int | float:
    if depth > 20:
        raise ValueError("Invalid expression: it is nested too deeply.")

    if isinstance(node, ast.Constant):
        value = node.value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Invalid expression: only numbers are allowed.")
        result = value
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate_node(node.left, depth + 1)
        right = _evaluate_node(node.right, depth + 1)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError(
                "Invalid expression: exponent must be between -100 and 100."
            )
        result = _BINARY_OPERATORS[type(node.op)](left, right)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        result = _UNARY_OPERATORS[type(node.op)](_evaluate_node(node.operand, depth + 1))
    else:
        raise ValueError("Invalid expression: only basic arithmetic is allowed.")

    if type(result) not in (int, float):
        raise ValueError("Invalid expression: only real numbers are supported.")
    if not math.isfinite(result) or abs(result) > _MAX_RESULT_MAGNITUDE:
        raise ValueError("Invalid expression: result is outside the supported range.")
    return result


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")

    if name == "get_current_datetime":
        if arguments:
            raise ValueError("get_current_datetime does not accept arguments.")
        return get_current_datetime()

    if name == "calculate":
        if set(arguments) != {"expression"}:
            raise ValueError("calculate requires only an expression argument.")
        return calculate(arguments["expression"])

    raise ValueError(f"Unknown tool: {name}")
