import unittest

from evals.evaluators import score_by_category, tool_selection_score


class EvaluatorTests(unittest.TestCase):
    def test_secondary_cases_use_f1_for_partial_credit(self):
        score = tool_selection_score(
            {"tool_names": ["read_file", "list_files"]},
            {"expected_tools": ["read_file", "write_file"]},
        )

        self.assertAlmostEqual(score, 0.5)

    def test_negative_case_fails_if_a_forbidden_tool_was_selected(self):
        score = score_by_category(
            {"tool_names": ["read_file"]},
            {
                "forbidden_tools": ["read_file"],
                "category": "negative",
            },
        )

        self.assertEqual(score, {"tools_avoided": 0.0})


if __name__ == "__main__":
    unittest.main()
