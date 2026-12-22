import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

from fastapi.testclient import TestClient

from agent import run
from agent.tools import TOOLS, calculate, execute_tool, get_current_datetime
import main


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
        def event(event_type, **values):
            return SimpleNamespace(event_type=event_type, **values)

        tool_response = [
            event(
                "step.start",
                index=0,
                step=SimpleNamespace(
                    model_dump=lambda **_: {
                        "type": "function_call",
                        "name": "calculate",
                        "arguments": {},
                        "id": "call-1",
                    }
                ),
            ),
            event(
                "step.delta",
                index=0,
                delta=SimpleNamespace(
                    model_dump=lambda **_: {
                        "type": "arguments_delta",
                        "arguments": '{"expression": "6 * 7"}',
                    }
                ),
            ),
            event("step.stop", index=0),
            event(
                "interaction.completed",
                interaction=SimpleNamespace(status="requires_action", usage=None),
            ),
        ]
        final_response = [
            event(
                "step.start",
                index=0,
                step=SimpleNamespace(
                    model_dump=lambda **_: {"type": "model_output"}
                ),
            ),
            event(
                "step.delta",
                index=0,
                delta=SimpleNamespace(
                    model_dump=lambda **_: {"type": "text", "text": "42"}
                ),
            ),
            event("step.stop", index=0),
            event(
                "interaction.completed",
                interaction=SimpleNamespace(status="completed", usage=None),
            ),
        ]
        interactions = SimpleNamespace(
            create=Mock(
                side_effect=[iter(tool_response), iter(final_response)]
            )
        )

        with patch.object(run, "client", SimpleNamespace(interactions=interactions)):
            answer = run.run_agent("What is 6 times 7?")

        self.assertEqual(answer, "42")
        first_request, second_request = interactions.create.call_args_list
        self.assertFalse(first_request.kwargs["store"])
        self.assertTrue(first_request.kwargs["stream"])
        self.assertFalse(second_request.kwargs["store"])
        function_result = next(
            item
            for item in second_request.kwargs["input"]
            if item["type"] == "function_result"
        )
        self.assertEqual(
            function_result,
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

    def test_chat_endpoint_emits_sse_completion_event(self):
        events = iter(
            [
                {"type": "token", "text": "Hello"},
                {"type": "done"},
            ]
        )
        with patch.object(main, "stream_agent", return_value=events):
            response = TestClient(main.app).post(
                "/api/chat", json={"message": "Say hello"}
            )

        self.assertTrue(
            response.headers["content-type"].startswith("text/event-stream")
        )
        self.assertIn('data: {"type": "token", "text": "Hello"}', response.text)
        self.assertIn('data: {"type":"done"}', response.text)

    def test_chat_endpoint_reports_stream_errors(self):
        def failing_stream(_):
            yield {"type": "token", "text": "Partial"}
            raise TimeoutError("provider timed out")

        with self.assertLogs(main.__name__, level="ERROR"):
            with patch.object(main, "stream_agent", side_effect=failing_stream):
                response = TestClient(main.app).post(
                    "/api/chat", json={"message": "Say hello"}
                )

        self.assertIn('data: {"type": "token", "text": "Partial"}', response.text)
        self.assertIn(
            'data: {"type": "error", "message": "The agent couldn\'t complete '
            'the request. Check the server terminal and try again."}',
            response.text,
        )
        self.assertNotIn('data: {"type":"done"}', response.text)

    def test_chat_endpoint_explains_provider_quota_errors(self):
        class ProviderRateLimitError(Exception):
            status_code = 429

        error = ProviderRateLimitError("quota exceeded")
        with self.assertLogs(main.__name__, level="ERROR"):
            with patch.object(main, "stream_agent", side_effect=error):
                response = TestClient(main.app).post(
                    "/api/chat", json={"message": "Say hello"}
                )

        self.assertIn("AI provider limit was reached", response.text)
        self.assertIn("Google AI Studio quota and billing", response.text)
        self.assertNotIn("quota exceeded", response.text)
        self.assertNotIn('data: {"type":"done"}', response.text)


if __name__ == "__main__":
    unittest.main()
