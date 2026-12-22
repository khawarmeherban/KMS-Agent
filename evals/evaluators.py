# Scorers: each takes what the agent did (output) and what we wanted (target)
# and returns a score from 0 to 1.


# Golden cases: did the model pick every tool we expected? 1 or 0.
def tools_selected(output: dict, target: dict) -> float:
    expected = set(target.get("expected_tools", []))
    return 1.0 if expected <= set(output["tool_names"]) else 0.0


# Negative cases: did the model stay away from the forbidden tools? 1 or 0.
def tools_avoided(output: dict, target: dict) -> float:
    forbidden = set(target.get("forbidden_tools", []))
    return 0.0 if forbidden & set(output["tool_names"]) else 1.0


# Secondary cases: partial credit, as an F1 score.
#   precision: of the tools it picked, how many did we expect?
#   recall:    of the tools we expected, how many did it pick?
def tool_selection_score(output: dict, target: dict) -> float:
    expected = set(target.get("expected_tools", []))
    selected = set(output["tool_names"])
    if not expected and not selected:
        return 1.0
    correct = len(expected & selected)
    if correct == 0:
        return 0.0
    precision = correct / len(selected)
    recall = correct / len(expected)
    return 2 * precision * recall / (precision + recall)


# Each category is scored by its own scorer, under its own name. A case only
# gets the score that fits it, so a golden case can't raise the negative average.
def score_by_category(output: dict, target: dict) -> dict[str, float]:
    match target["category"]:
        case "golden":
            return {"tools_selected": tools_selected(output, target)}
        case "negative":
            return {"tools_avoided": tools_avoided(output, target)}
        case "secondary":
            return {"selection_score": tool_selection_score(output, target)}
    raise ValueError(f"Unknown category: {target['category']}")
