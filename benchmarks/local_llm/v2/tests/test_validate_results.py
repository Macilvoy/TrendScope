import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.validate_results import validate_run, validate_task_definitions


TASKS = [
    {"task_id": "agent_001", "category": "agent"},
    {"task_id": "coding_001", "category": "coding"},
]


def make_run():
    return {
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
                "finish_reason": "stop",
            },
            {
                "task_id": "coding_001",
                "category": "coding",
                "repeat": 1,
                "status": "success",
                "response": "def even_numbers(values): return []",
                "reasoning_content": "",
                "finish_reason": "stop",
            },
        ],
    }


VALID_TASK_DEFINITIONS = [
    {
        "task_id": "agent_001",
        "category": "agent",
        "title": "Agent tool call",
        "prompt": "Call the requested tool.",
        "evaluator": "json_exact",
        "expected": {"tool_name": "get_model_status", "arguments": {}},
    },
    {
        "task_id": "reasoning_001",
        "category": "reasoning",
        "title": "Simple calculation",
        "prompt": "Calculate the answer.",
        "evaluator": "numeric_answer",
        "expected": 120,
        "tolerance": 0,
    },
    {
        "task_id": "coding_001",
        "category": "coding",
        "title": "Even numbers",
        "prompt": "Write the function.",
        "evaluator": "code_static",
        "rubric": ["Returns even integers."],
    },
]


class TaskDefinitionTests(unittest.TestCase):
    def test_valid_task_definitions_pass(self):
        self.assertEqual(
            validate_task_definitions(VALID_TASK_DEFINITIONS), []
        )

    def test_duplicate_task_id_fails(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        tasks[1]["task_id"] = tasks[0]["task_id"]
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("duplicate task_id" in error for error in errors))

    def test_missing_prompt_fails(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        del tasks[0]["prompt"]
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("prompt" in error for error in errors))

    def test_unsupported_evaluator_fails(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        tasks[0]["evaluator"] = "semantic_guess"
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("unsupported evaluator" in error for error in errors))

    def test_json_exact_requires_expected(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        del tasks[0]["expected"]
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("no expected value" in error for error in errors))

    def test_numeric_expected_must_be_a_number(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        tasks[1]["expected"] = True
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("expected is not a number" in error for error in errors))

    def test_code_static_requires_rubric(self):
        tasks = [dict(task) for task in VALID_TASK_DEFINITIONS]
        tasks[2]["rubric"] = []
        errors = validate_task_definitions(tasks)
        self.assertTrue(any("invalid rubric" in error for error in errors))

    def test_empty_task_list_fails(self):
        self.assertTrue(validate_task_definitions([]))


class ValidRunTests(unittest.TestCase):
    def test_valid_run_passes(self):
        self.assertEqual(validate_run(make_run(), TASKS), [])

    def test_valid_error_result_passes(self):
        run = make_run()
        run["results"][1] = {
            "task_id": "coding_001",
            "category": "coding",
            "repeat": 1,
            "status": "error",
            "error": "Connection failed",
        }
        run["success_count"] = 1
        run["error_count"] = 1
        self.assertEqual(validate_run(run, TASKS), [])

    def test_valid_skipped_result_passes(self):
        run = make_run()
        run["results"][1] = {
            "task_id": "coding_001",
            "category": "coding",
            "repeat": 1,
            "status": "skipped",
            "reason": "Earlier task failed.",
        }
        run["success_count"] = 1
        run["skipped_count"] = 1
        self.assertEqual(validate_run(run, TASKS), [])

    def test_skipped_result_without_reason_fails(self):
        run = make_run()
        run["results"][1] = {
            "task_id": "coding_001",
            "category": "coding",
            "repeat": 1,
            "status": "skipped",
        }
        run["success_count"] = 1
        run["skipped_count"] = 1
        errors = validate_run(run, TASKS)
        self.assertTrue(any("skipped" in error and "reason" in error for error in errors))

    def test_valid_incomplete_result_passes(self):
        run = make_run()
        run["results"][1]["status"] = "incomplete"
        run["results"][1]["finish_reason"] = "length"
        run["incomplete_count"] = 1
        run["success_count"] = 1
        self.assertEqual(validate_run(run, TASKS), [])


class InvalidRunTests(unittest.TestCase):
    def test_wrong_benchmark_version_fails(self):
        run = make_run()
        run["benchmark_version"] = "1.0"
        self.assertTrue(validate_run(run, TASKS))

    def test_duplicate_task_repeat_fails(self):
        run = make_run()
        duplicate = dict(run["results"][0])
        run["results"].append(duplicate)
        run["total_attempts"] = 3
        run["success_count"] = 3
        errors = validate_run(run, TASKS)
        self.assertTrue(any("Duplicate task/repeat" in e for e in errors))

    def test_missing_task_result_fails(self):
        run = make_run()
        run["results"].pop()
        run["total_attempts"] = 1
        run["success_count"] = 1
        errors = validate_run(run, TASKS)
        self.assertTrue(any("Missing result" in e for e in errors))

    def test_unknown_task_fails(self):
        run = make_run()
        run["results"][0]["task_id"] = "unknown_001"
        errors = validate_run(run, TASKS)
        self.assertTrue(any("unexpected task_id" in e for e in errors))

    def test_wrong_category_fails(self):
        run = make_run()
        run["results"][0]["category"] = "coding"
        errors = validate_run(run, TASKS)
        self.assertTrue(any("category mismatch" in e for e in errors))

    def test_missing_response_fails(self):
        run = make_run()
        del run["results"][0]["response"]
        errors = validate_run(run, TASKS)
        self.assertTrue(any("no string response" in e for e in errors))

    def test_invalid_status_fails(self):
        run = make_run()
        run["results"][0]["status"] = "maybe"
        errors = validate_run(run, TASKS)
        self.assertTrue(any("invalid status" in e for e in errors))

    def test_status_counter_mismatch_fails(self):
        run = make_run()
        run["success_count"] = 99
        errors = validate_run(run, TASKS)
        self.assertTrue(any("success_count" in e for e in errors))

    def test_invalid_incomplete_finish_reason_fails(self):
        run = make_run()
        run["results"][0]["status"] = "incomplete"
        run["incomplete_count"] = 1
        run["success_count"] = 1
        run["results"][0]["finish_reason"] = "stop"
        errors = validate_run(run, TASKS)
        self.assertTrue(any("finish_reason" in e for e in errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)
