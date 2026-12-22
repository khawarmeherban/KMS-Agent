from evals.evaluators import score_by_category
from evals.executors import single_turn_with_mocks
from evals.run_evals import load_dataset, run_evals

run_evals(
    group_name="shell-tools-selection",
    data=load_dataset("shell_tools"),
    executor=single_turn_with_mocks,
    evaluators={"tool_selection": score_by_category},
)
