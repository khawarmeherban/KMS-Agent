import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

from agent import run
from agent.tools import TOOLS, calculate, execute_tool, get_current_datetime


class CalculatorTests(unittest.TestCase):
    def test_calculates_parenthesized_arithmetic(self):
        self.assertEqual(
            calculate("(2 + 3) * 4")["result"],
            20,
        )

    def test_rejects_code_execution(self):
        with self.assertRaises(ValueError):
            calculate("__import__('os').getcwd()")

    def test_rejects_excessive_exponents(self):
        with self.assertRaises(ValueError):
            calculate("2 ** 101")

    def test_rejects_complex_results(self):
        with self.assertRaises(ValueError):
            calculate("(-1) ** 0.5")

    def test_rejects_unknown_tool_arguments(self):
        with self.assertRaises(ValueError):
            execute_tool("calculate", {"expression": "1 + 1", "extra": True})


class DateTimeToolTests(unittest.TestCase):
    def test_returns_timezone_aware_datetime(self):
        value = get_current_datetime()["datetime"]
        self.assertRegex(value, r"\d{4}-\d{2}-\d{2}T.*[+-]\d{2}:\d{2}$")

    def test_google_search_is_enabled(self):
        self.assertIn({"type": "google_search"}, TOOLS)


class AgentLoopTests(unittest.TestCase):
    def test_runs_function_call_statelessly_then_returns_answer(self):
        function_call = SimpleNamespace(
            type="function_call",
            name="calculate",
            arguments={"expression": "6 * 7"},
            id="call-1",
            model_dump=lambda: {
                "type": "function_call",
                "name": "calculate",
                "arguments": {"expression": "6 * 7"},
                "id": "call-1",
            },
        )
        tool_response = SimpleNamespace(
            steps=[function_call],
            usage=None,
        )
        final_response = SimpleNamespace(
            steps=[],
            usage=None,
            output_text="42",
        )
        interactions = SimpleNamespace(
            create=Mock(side_effect=[tool_response, final_response])
        )

        with patch.object(run, "client", SimpleNamespace(interactions=interactions)):
            answer = run.run_agent("What is 6 times 7?")

        self.assertEqual(answer, "42")
        first_request, second_request = interactions.create.call_args_list
        self.assertFalse(first_request.kwargs["store"])
        self.assertEqual(
            second_request.kwargs["input"][-1],
            {
                "type": "function_result",
                "name": "calculate",
                "call_id": "call-1",
                "result": [
                    {
                        "type": "text",
                        "text": '{"expression": "6 * 7", "result": 42}',
                    }
                ],
            },
        )


if __name__ == "__main__":
    unittest.main()
