import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.score_results import (
    build_report,
    check_code,
    check_json,
    check_numeric,
    evaluate,
    process_benchmark,
)


class JsonScoringTests(unittest.TestCase):
    def setUp(self):
        self.task = {
            "expected": {
                "name": "TrendScope",
                "count": 3,
                "active": True
            }
        }

    def test_exact_json_passes(self):
        passed, _ = check_json(
            '{"name":"TrendScope","count":3,"active":true}',
            self.task
        )
        self.assertTrue(passed)

    def test_key_order_does_not_matter(self):
        passed, _ = check_json(
            '{"active":true,"count":3,"name":"TrendScope"}',
            self.task
        )
        self.assertTrue(passed)

    def test_extra_key_fails(self):
        passed, _ = check_json(
            '{"name":"TrendScope","count":3,"active":true,"extra":1}',
            self.task
        )
        self.assertFalse(passed)

    def test_boolean_is_not_integer(self):
        passed, _ = check_json(
            '{"name":"TrendScope","count":3,"active":1}',
            self.task
        )
        self.assertFalse(passed)

    def test_invalid_json_fails(self):
        passed, _ = check_json('not json', self.task)
        self.assertFalse(passed)

    def test_markdown_fenced_json_passes(self):
        response = """```json
{"name":"TrendScope","count":3,"active":true}
```"""
        passed, _ = check_json(response, self.task)
        self.assertTrue(passed)

    def test_json_after_thinking_and_explanation_passes(self):
        response = """<think>
I should reason about the expected fields first.
</think>
Here is the result:
```json
{"name":"TrendScope","count":3,"active":true}
```"""
        passed, _ = check_json(response, self.task)
        self.assertTrue(passed)

    def test_json_surrounded_by_prose_passes(self):
        response = 'Final answer: {"name":"TrendScope","count":3,"active":true}'
        passed, _ = check_json(response, self.task)
        self.assertTrue(passed)


class NumericScoringTests(unittest.TestCase):
    def test_exact_numeric_answer(self):
        passed, _ = check_numeric(
            "120",
            {"expected": 120, "tolerance": 0}
        )
        self.assertTrue(passed)

    def test_wrong_numeric_answer(self):
        passed, _ = check_numeric(
            "121",
            {"expected": 120, "tolerance": 0}
        )
        self.assertFalse(passed)


class CodingScoringTests(unittest.TestCase):
    LIST_COMP = """
def even_numbers(values):
    return [x for x in values if type(x) is int and x % 2 == 0]
"""

    FOR_LOOP = """
def even_numbers(values):
    result = []
    for x in values:
        if type(x) is int and x % 2 == 0:
            result.append(x)
    return result
"""

    BOOL_BUG = """
def even_numbers(values):
    return [x for x in values if isinstance(x, int) and x % 2 == 0]
"""

    MUTATES_INPUT = """
def even_numbers(values):
    values.append(100)
    return [x for x in values if type(x) is int and x % 2 == 0]
"""

    def test_list_comprehension_passes(self):
        score, _ = check_code(self.LIST_COMP)
        self.assertEqual(score, 100)

    def test_for_loop_passes(self):
        score, _ = check_code(self.FOR_LOOP)
        self.assertEqual(score, 100)

    def test_fenced_code_after_thinking_passes(self):
        response = """<think>
I need to build a new list and exclude booleans.
</think>
Here is the implementation:
```python
def even_numbers(values):
    result = []
    for value in values:
        if type(value) is int and value % 2 == 0:
            result.append(value)
    return result
```"""
        score, _ = check_code(response)
        self.assertEqual(score, 100)

    def test_boolean_bug_is_detected(self):
        score, _ = check_code(self.BOOL_BUG)
        self.assertLess(score, 100)

    def test_input_mutation_is_detected(self):
        score, _ = check_code(self.MUTATES_INPUT)
        self.assertLess(score, 100)

    def test_custom_function_name_and_multiple_parameters(self):
        task = {
            "code": {
                "function_name": "combine",
                "parameters": ["first", "second"],
                "tests": [
                    {
                        "args": [[1, 2], [3]],
                        "expected": [1, 2, 3],
                        "require_new_list": True,
                        "preserve_arguments": True
                    }
                ]
            }
        }
        response = """
def combine(first, second):
    return first + second
"""
        score, _ = check_code(response, task)
        self.assertEqual(score, 100)

    def test_exact_output_types_are_required(self):
        task = {
            "code": {
                "function_name": "make_values",
                "parameters": [],
                "tests": [
                    {"args": [], "expected": [1]}
                ]
            }
        }
        response = """
def make_values():
    return [True]
"""
        score, _ = check_code(response, task)
        self.assertEqual(score, 0)

    def test_mutation_of_any_configured_argument_is_detected(self):
        task = {
            "code": {
                "function_name": "combine",
                "parameters": ["first", "second"],
                "tests": [
                    {
                        "args": [[1], [2]],
                        "expected": [2],
                        "preserve_arguments": True
                    }
                ]
            }
        }
        response = """
def combine(first, second):
    first.append(99)
    return second
"""
        score, _ = check_code(response, task)
        self.assertEqual(score, 0)

    def test_unsupported_syntax_is_rejected(self):
        score, _ = check_code(
            "import os\ndef even_numbers(values): return values"
        )
        self.assertEqual(score, 0)

    def test_invalid_python_is_rejected(self):
        score, _ = check_code("def even_numbers(values)")
        self.assertEqual(score, 0)


class SkippedScoringTests(unittest.TestCase):
    def test_skipped_attempt_has_no_score(self):
        evaluation = evaluate(
            {},
            {
                "status": "skipped",
                "reason": "Earlier task failed."
            }
        )

        self.assertEqual(evaluation["status"], "skipped")
        self.assertIsNone(evaluation["score"])
        self.assertIn("Earlier task failed.", evaluation["details"])

    def test_skipped_attempt_without_reason_uses_default(self):
        evaluation = evaluate({}, {"status": "skipped"})

        self.assertEqual(evaluation["status"], "skipped")
        self.assertIsNone(evaluation["score"])
        self.assertIn("Task was not attempted.", evaluation["details"])


class ResultStatusTests(unittest.TestCase):
    def test_incomplete_generation_is_not_scored(self):
        result = evaluate(
            {"evaluator": "json_exact", "expected": {}},
            {"status": "incomplete", "response": "{}"}
        )
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["score"])



class ReportAggregationTests(unittest.TestCase):
    def setUp(self):
        self.tasks = {
            "coding": {},
            "reasoning": {},
            "memory": {}
        }
        self.benchmark = {
            "model": "test-model",
            "repeat_count": 2
        }
        self.results = [
            {
                "category": "coding",
                "evaluation": {"score": 100}
            },
            {
                "category": "coding",
                "evaluation": {"score": 80}
            },
            {
                "category": "reasoning",
                "evaluation": {"score": 60}
            },
            {
                "category": "memory",
                "evaluation": {"score": None}
            }
        ]

    def test_counts_unique_tasks_and_total_attempts(self):
        report = build_report(
            self.benchmark, "test.json", self.tasks, self.results
        )
        self.assertEqual(report["task_count"], 3)
        self.assertEqual(report["unique_tasks_scored"], 2)
        self.assertEqual(report["repeat_count"], 2)
        self.assertEqual(report["attempt_count"], 4)
        self.assertEqual(report["automatically_scored"], 3)

    def test_average_uses_scored_attempts(self):
        report = build_report(
            self.benchmark, "test.json", self.tasks, self.results
        )
        self.assertEqual(report["average_score"], 80.0)

    def test_no_scored_attempts_returns_none_average(self):
        report = build_report(
            self.benchmark,
            "test.json",
            self.tasks,
            [{"category": "coding", "evaluation": {"score": None}}]
        )
        self.assertIsNone(report["average_score"])
        self.assertEqual(report["automatically_scored"], 0)

    def test_missing_repeat_count_defaults_to_one(self):
        report = build_report(
            {"model": "test-model"}, "test.json", self.tasks, []
        )
        self.assertEqual(report["repeat_count"], 1)
        self.assertEqual(report["attempt_count"], 0)




class ScoringPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tasks = {
            "agent_001": {
                "task_id": "agent_001",
                "category": "agent",
                "title": "Agent tool call",
                "evaluator": "json_exact",
                "expected": {
                    "tool_name": "get_model_status",
                    "arguments": {}
                }
            },
            "coding_001": {
                "task_id": "coding_001",
                "category": "coding",
                "title": "Even numbers",
                "evaluator": "code_static"
            }
        }

        self.validation_tasks = [
            {"task_id": "agent_001", "category": "agent"},
            {"task_id": "coding_001", "category": "coding"}
        ]

        self.benchmark = {
            "benchmark_version": "2.0",
            "model": "test-model",
            "base_url": "http://localhost:8888/v1",
            "task_count": 2,
            "repeat_count": 1,
            "total_attempts": 2,
            "success_count": 2,
            "incomplete_count": 0,
            "error_count": 0,
            "skipped_count": 0,
            "results": [
                {
                    "task_id": "agent_001",
                    "category": "agent",
                    "repeat": 1,
                    "status": "success",
                    "response": '{"tool_name":"get_model_status","arguments":{}}',
                    "reasoning_content": "",
                    "finish_reason": "stop"
                },
                {
                    "task_id": "coding_001",
                    "category": "coding",
                    "repeat": 1,
                    "status": "success",
                    "response": (
                        "def even_numbers(values):\n"
                        "    return [x for x in values "
                        "if type(x) is int and x % 2 == 0]"
                    ),
                    "reasoning_content": "",
                    "finish_reason": "stop"
                }
            ]
        }

    def run_pipeline(self, benchmark):
        with (
            patch(
                "runner.score_results.load_validation_tasks",
                return_value=self.validation_tasks
            ),
            patch(
                "runner.score_results.load_tasks",
                return_value=self.tasks
            )
        ):
            return process_benchmark(benchmark, "synthetic_run.json")

    def test_valid_run_is_validated_and_scored(self):
        report, scored = self.run_pipeline(self.benchmark)

        self.assertEqual(report["task_count"], 2)
        self.assertEqual(report["attempt_count"], 2)
        self.assertEqual(report["automatically_scored"], 2)
        self.assertEqual(report["average_score"], 100.0)
        self.assertEqual(len(scored), 2)
        self.assertTrue(
            all(item["evaluation"]["score"] == 100 for item in scored)
        )

    def test_multiple_tasks_in_same_category_are_scored_by_task_id(self):
        tasks = {
            "coding_001": {
                "task_id": "coding_001",
                "category": "coding",
                "title": "First coding task",
                "evaluator": "json_exact",
                "expected": {"answer": "first"}
            },
            "coding_002": {
                "task_id": "coding_002",
                "category": "coding",
                "title": "Second coding task",
                "evaluator": "json_exact",
                "expected": {"answer": "second"}
            }
        }

        validation_tasks = [
            {"task_id": "coding_001", "category": "coding"},
            {"task_id": "coding_002", "category": "coding"}
        ]

        benchmark = {
            **self.benchmark,
            "task_count": 2,
            "total_attempts": 2,
            "success_count": 2,
            "results": [
                {
                    "task_id": "coding_001",
                    "category": "coding",
                    "repeat": 1,
                    "status": "success",
                    "response": '{"answer":"first"}',
                    "finish_reason": "stop"
                },
                {
                    "task_id": "coding_002",
                    "category": "coding",
                    "repeat": 1,
                    "status": "success",
                    "response": '{"answer":"second"}',
                    "finish_reason": "stop"
                }
            ]
        }

        with (
            patch(
                "runner.score_results.load_validation_tasks",
                return_value=validation_tasks
            ),
            patch(
                "runner.score_results.load_tasks",
                return_value=tasks
            )
        ):
            report, scored = process_benchmark(
                benchmark, "same_category_run.json"
            )

        self.assertEqual(report["task_count"], 2)
        self.assertEqual(len(scored), 2)
        self.assertEqual(
            [item["title"] for item in scored],
            ["First coding task", "Second coding task"]
        )
        self.assertEqual(
            [item["evaluation"]["score"] for item in scored],
            [100, 100]
        )

    def test_invalid_run_is_rejected_before_scoring(self):
        invalid = {
            **self.benchmark,
            "results": [dict(self.benchmark["results"][0])]
        }
        invalid["total_attempts"] = 1
        invalid["success_count"] = 1

        with self.assertRaises(ValueError):
            self.run_pipeline(invalid)



class ReliabilityMetricsTests(unittest.TestCase):
    def test_report_separates_answer_quality_from_attempt_reliability(self):
        scored = [
            {"task_id": "task_001", "category": "agent",
             "evaluation": {"status": "passed", "score": 100}},
            {"task_id": "task_001", "category": "agent",
             "evaluation": {"status": "failed", "score": 0}},
            {"task_id": "task_002", "category": "coding",
             "evaluation": {"status": "partial", "score": 50}},
            {"task_id": "task_003", "category": "reasoning",
             "evaluation": {"status": "incomplete", "score": None}},
            {"task_id": "task_004", "category": "memory",
             "evaluation": {"status": "request_failed", "score": None}},
            {"task_id": "task_005", "category": "trendscope",
             "evaluation": {"status": "skipped", "score": None}}
        ]

        report = build_report(
            {"model": "test-model", "repeat_count": 2},
            Path("test_run.json"),
            {
                "agent": {}, "coding": {}, "reasoning": {},
                "memory": {}, "trendscope": {}
            },
            scored
        )

        self.assertEqual(report["average_score"], 50.0)
        self.assertEqual(report["unique_tasks_scored"], 2)
        self.assertEqual(report["attempt_count"], 6)
        self.assertEqual(report["automatically_scored"], 3)
        self.assertEqual(report["response_completion_rate_percent"], 50.0)
        self.assertEqual(report["scoring_coverage_percent"], 50.0)
        self.assertEqual(report["incomplete_count"], 1)
        self.assertEqual(report["request_failed_count"], 1)
        self.assertEqual(report["skipped_count"], 1)

    def test_reliability_percentages_are_none_when_there_are_no_attempts(self):
        report = build_report(
            {"model": "test-model"},
            Path("empty_run.json"),
            {"agent": {}},
            []
        )

        self.assertIsNone(report["response_completion_rate_percent"])
        self.assertIsNone(report["scoring_coverage_percent"])
        self.assertEqual(report["incomplete_count"], 0)
        self.assertEqual(report["request_failed_count"], 0)
        self.assertEqual(report["skipped_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
