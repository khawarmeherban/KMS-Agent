import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from agents.callbacks import AgentCallbacks
from agents.run import add_delta, run_agent


class AgentLoopTests(unittest.TestCase):
    def test_runs_tool_then_uses_its_result(self):
        tool_call = {
            "type": "function_call",
            "id": "clock-1",
            "name": "get_date_time",
            "arguments": {},
        }
        final_answer = {
            "type": "model_output",
            "content": [{"type": "text", "text": "Today is Tuesday."}],
        }
        with (
            patch(
                "agents.run.stream_model",
                side_effect=[
                    ([tool_call], "requires_action"),
                    ([final_answer], "completed"),
                ],
            ) as stream_model,
            patch("agents.run.execute_tool", return_value="Tuesday") as execute_tool,
        ):
            answer = run_agent("What day is it?")

        self.assertEqual(answer, "Today is Tuesday.")
        execute_tool.assert_called_once_with("get_date_time", {})
        self.assertEqual(
            stream_model.call_args_list[1].args[0][-2],
            {
                "type": "function_result",
                "call_id": "clock-1",
                "name": "get_date_time",
                "result": "Tuesday",
            },
        )

    def test_loop_cap_returns_a_clear_message(self):
        tool_call = {
            "type": "function_call",
            "id": "clock-1",
            "name": "get_date_time",
            "arguments": {},
        }
        tokens = []
        callbacks = AgentCallbacks(on_token=tokens.append)
        with (
            patch("agents.run.MAX_ROUNDS", 1),
            patch(
                "agents.run.stream_model",
                return_value=([tool_call], "requires_action"),
            ),
            patch("agents.run.execute_tool", return_value="Tuesday"),
        ):
            answer = run_agent("What day is it?", callbacks)

        self.assertIn("stopped after 1 rounds", answer)
        self.assertEqual(tokens, [answer])

    def test_add_delta_keeps_partial_text_and_arguments(self):
        step = {"content": []}
        arguments = {}
        tokens = []
        callbacks = AgentCallbacks(on_token=tokens.append)

        add_delta(step, SimpleNamespace(type="text", text="Hello"), 0, arguments, callbacks)
        add_delta(
            step,
            SimpleNamespace(type="arguments_delta", arguments='{"sides":6}'),
            1,
            arguments,
            callbacks,
        )

        self.assertEqual(tokens, ["Hello"])
        self.assertEqual(step["content"], [{"type": "text", "text": "Hello"}])
        self.assertEqual(arguments[1], '{"sides":6}')


if __name__ == "__main__":
    unittest.main()
