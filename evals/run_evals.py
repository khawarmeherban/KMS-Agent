import json
import os
from collections import defaultdict
from pathlib import Path

from lmnr import evaluate

DATA_FOLDER = Path(__file__).parent / "data"


def load_dataset(name: str) -> list[dict]:
    return json.loads((DATA_FOLDER / f"{name}.json").read_text())


# With a Laminar key, the results go to the Laminar dashboard, where you can
# compare one run with the last. Without one, we run the same cases here and
# print the scores.
def run_evals(group_name: str, data: list[dict], executor, evaluators: dict) -> None:
    if os.environ.get("LMNR_PROJECT_API_KEY"):
        evaluate(
            data=data, executor=executor, evaluators=evaluators, group_name=group_name
        )
        return

    print(f"\n{group_name} (no LMNR_PROJECT_API_KEY, so the results stay here)\n")
    scores = defaultdict(list)
    for case in data:
        output = executor(case["data"])
        for evaluator in evaluators.values():
            for name, score in evaluator(output, case["target"]).items():
                scores[name].append(score)
                mark = "pass" if score == 1 else "FAIL"
                picked = ", ".join(output["tool_names"]) or "no tool"
                print(
                    f"  {mark}  {name} {score:.2f}  {case['data']['prompt']!r} -> {picked}"
                )

    print()
    for name, values in scores.items():
        print(
            f"  {name}: {sum(values) / len(values):.2f} average over {len(values)} cases"
        )
