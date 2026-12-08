import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner import run_benchmark


def sse_event(payload):
    return f"data: {json.dumps(payload)}\n\n".encode("utf-8")


class StreamingTests(unittest.TestCase):
    @patch("runner.run_benchmark.urllib.request.urlopen")
    def test_stream_combines_content_and_reasoning(self, mock_urlopen):
        stream = b"".join([
            sse_event({
                "choices": [
                    {"delta": {"role": "assistant"}, "finish_reason": None}
                ]
            }),
            sse_event({
                "choices": [
                    {"delta": {"content": "Hello "}, "finish_reason": None}
                ]
            }),
            sse_event({
                "choices": [
                    {"delta": {"reasoning_content": "Thinking..."}, "finish_reason": None}
                ]
            }),
            sse_event({
                "choices": [
                    {"delta": {"content": "world"}, "finish_reason": None}
                ]
            }),
            sse_event({
                "choices": [],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 4,
                    "total_tokens": 16
                }
            }),
            sse_event({
                "choices": [
                    {"delta": {}, "finish_reason": "stop"}
                ]
            }),
            b"data: [DONE]\n\n"
        ])

        mock_urlopen.return_value = io.BytesIO(stream)

        result = run_benchmark.request_stream(
            "http://localhost/v1/chat/completions",
            "test-token",
            {"model": "test", "messages": []}
        )

        self.assertEqual(result["content"], "Hello world")
        self.assertEqual(result["reasoning"], "Thinking...")
        self.assertEqual(result["usage"]["prompt_tokens"], 12)
        self.assertEqual(result["usage"]["completion_tokens"], 4)
        self.assertEqual(result["finish_reason"], "stop")
        self.assertIsNotNone(result["time_to_first_token_seconds"])
        self.assertIsNotNone(result["generation_seconds"])
        mock_urlopen.assert_called_once()

    @patch("runner.run_benchmark.urllib.request.urlopen")
    def test_empty_stream_returns_empty_result(self, mock_urlopen):
        mock_urlopen.return_value = io.BytesIO(b"")

        result = run_benchmark.request_stream(
            "http://localhost/v1/chat/completions",
            "test-token",
            {"model": "test", "messages": []}
        )

        self.assertEqual(result["content"], "")
        self.assertEqual(result["reasoning"], "")
        self.assertEqual(result["usage"], {})
        self.assertIsNone(result["finish_reason"])
        self.assertIsNone(result["time_to_first_token_seconds"])
        self.assertIsNone(result["generation_seconds"])

    @patch("runner.run_benchmark.urllib.request.urlopen")
    def test_stream_without_usage_still_returns_content(self, mock_urlopen):
        stream = b"".join([
            sse_event({
                "choices": [
                    {"delta": {"content": "Answer"}, "finish_reason": None}
                ]
            }),
            sse_event({
                "choices": [
                    {"delta": {}, "finish_reason": "length"}
                ]
            }),
            b"data: [DONE]\n\n"
        ])
        mock_urlopen.return_value = io.BytesIO(stream)

        result = run_benchmark.request_stream(
            "http://localhost/v1/chat/completions",
            "test-token",
            {"model": "test", "messages": []}
        )

        self.assertEqual(result["content"], "Answer")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["finish_reason"], "length")

    @patch("runner.run_benchmark.urllib.request.urlopen")
    def test_network_error_is_propagated(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError("connection refused")

        with self.assertRaises(urllib.error.URLError):
            run_benchmark.request_stream(
                "http://localhost/v1/chat/completions",
                "test-token",
                {"model": "test", "messages": []}
            )


class ModelListTests(unittest.TestCase):
    @patch("runner.run_benchmark.urllib.request.urlopen")
    def test_request_json_parses_models_response(self, mock_urlopen):
        response_data = {
            "data": [
                {"id": "test-model"}
            ]
        }
        mock_urlopen.return_value = io.BytesIO(
            json.dumps(response_data).encode("utf-8")
        )

        result = run_benchmark.request_json(
            "http://localhost/v1/models",
            "test-token"
        )

        self.assertEqual(result, response_data)

        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost/v1/models")
        self.assertEqual(
            request.get_header("Authorization"),
            "Bearer test-token"
        )


class TaskLoadingTests(unittest.TestCase):
    def test_load_tasks_reads_jsonl_and_assigns_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)

            (tasks_dir / "coding.jsonl").write_text(
                '{"prompt":"Test coding"}\n',
                encoding="utf-8"
            )
            (tasks_dir / "agent.jsonl").write_text(
                '{"task_id":"custom_agent","category":"agent","prompt":"Test agent"}\n',
                encoding="utf-8"
            )

            with patch.object(run_benchmark, "TASKS_DIR", tasks_dir):
                tasks = run_benchmark.load_tasks()

        self.assertEqual(len(tasks), 2)
        self.assertEqual(
            [task["category"] for task in tasks],
            ["agent", "coding"]
        )
        self.assertEqual(tasks[0]["task_id"], "custom_agent")
        self.assertEqual(tasks[1]["task_id"], "coding_001")

class TaskStartupValidationTests(unittest.TestCase):
    VALID_TASKS = [
        {
            "task_id": "agent_001",
            "category": "agent",
            "title": "Agent tool call",
            "prompt": "Call the requested tool.",
            "evaluator": "json_exact",
            "expected": {"tool_name": "get_model_status", "arguments": {}},
        }
    ]

    def test_valid_task_definitions_pass_startup_validation(self):
        run_benchmark.validate_tasks_before_run(self.VALID_TASKS)

    def test_invalid_task_definitions_stop_startup(self):
        invalid_tasks = [dict(self.VALID_TASKS[0])]
        del invalid_tasks[0]["expected"]

        with self.assertRaises(SystemExit) as context:
            run_benchmark.validate_tasks_before_run(invalid_tasks)

        self.assertEqual(context.exception.code, 1)

    @patch.dict("os.environ", {}, clear=True)
    @patch("runner.run_benchmark.request_json")
    @patch("runner.run_benchmark.load_tasks")
    @patch("runner.run_benchmark.load_json")
    def test_invalid_tasks_fail_before_api_request(
        self, mock_load_json, mock_load_tasks, mock_request_json
    ):
        mock_load_json.return_value = {"api_key_env": "UNSLOTH_API_KEY"}
        invalid_tasks = [dict(self.VALID_TASKS[0])]
        del invalid_tasks[0]["expected"]
        mock_load_tasks.return_value = invalid_tasks

        with self.assertRaises(SystemExit):
            run_benchmark.main()

        mock_request_json.assert_not_called()


class ExecutionFlowTests(unittest.TestCase):
    TASKS = [
        {
            "task_id": "task_001",
            "category": "agent",
            "title": "Agent test",
            "prompt": "First task",
            "evaluator": "json_exact",
            "expected": {"ok": True}
        },
        {
            "task_id": "task_002",
            "category": "coding",
            "title": "Coding test",
            "prompt": "Second task",
            "evaluator": "json_exact",
            "expected": {"ok": True}
        },
        {
            "task_id": "task_003",
            "category": "reasoning",
            "title": "Reasoning test",
            "prompt": "Third task",
            "evaluator": "json_exact",
            "expected": {"ok": True}
        }
    ]

    def run_with_mocks(self, output_dir, continue_on_error, repeats,
                       stream_side_effect):
        config = {
            "benchmark_version": "2.0",
            "api_key_env": "UNSLOTH_API_KEY",
            "base_url": "http://localhost:8888/v1",
            "model": "auto",
            "request": {
                "temperature": 0,
                "max_tokens": 128,
                "timeout_seconds": 30
            },
            "execution": {
                "repeats": repeats,
                "continue_on_error": continue_on_error
            }
        }

        with (
            patch.dict(
                "os.environ",
                {"UNSLOTH_API_KEY": "test-token"},
                clear=True
            ),
            patch.object(
                run_benchmark, "load_json", return_value=config
            ),
            patch.object(
                run_benchmark, "load_tasks", return_value=self.TASKS
            ),
            patch.object(
                run_benchmark,
                "request_json",
                return_value={"data": [{"id": "mock-model"}]}
            ),
            patch.object(
                run_benchmark,
                "request_stream",
                side_effect=stream_side_effect
            ) as mock_stream,
            patch.object(run_benchmark, "RESULTS_DIR", output_dir)
        ):
            run_benchmark.main()

        result_files = list(output_dir.glob("run_*.json"))
        self.assertEqual(len(result_files), 1)

        with result_files[0].open(encoding="utf-8") as file:
            output = json.load(file)

        return output, mock_stream

    @staticmethod
    def successful_stream():
        return {
            "content": "Mock answer",
            "reasoning": "",
            "usage": {
                "prompt_tokens": 5,
                "completion_tokens": 3,
                "total_tokens": 8
            },
            "finish_reason": "stop",
            "latency_seconds": 0.01,
            "time_to_first_token_seconds": 0.005,
            "generation_seconds": 0.01
        }

    def test_stop_on_error_skips_remaining_tasks_and_repeats(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)

            output, mock_stream = self.run_with_mocks(
                output_dir,
                continue_on_error=False,
                repeats=2,
                stream_side_effect=RuntimeError("simulated API failure")
            )

        self.assertEqual(mock_stream.call_count, 1)
        self.assertEqual(output["task_count"], 3)
        self.assertEqual(output["repeat_count"], 2)
        self.assertEqual(output["total_attempts"], 6)
        self.assertEqual(output["success_count"], 0)
        self.assertEqual(output["error_count"], 1)
        self.assertEqual(output["skipped_count"], 5)

        statuses = {
            (item["task_id"], item["repeat"]): item["status"]
            for item in output["results"]
        }

        self.assertEqual(statuses[("task_001", 1)], "error")

        for repeat in (1, 2):
            for task in self.TASKS:
                if (task["task_id"], repeat) == ("task_001", 1):
                    continue
                self.assertEqual(
                    statuses[(task["task_id"], repeat)],
                    "skipped"
                )

        self.assertTrue(
            all(
                item.get("reason")
                for item in output["results"]
                if item["status"] == "skipped"
            )
        )

    def test_continue_on_error_attempts_all_tasks_and_repeats(self):
        side_effects = [
            RuntimeError("simulated API failure"),
            self.successful_stream(),
            self.successful_stream(),
            self.successful_stream(),
            self.successful_stream(),
            self.successful_stream()
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)

            output, mock_stream = self.run_with_mocks(
                output_dir,
                continue_on_error=True,
                repeats=2,
                stream_side_effect=side_effects
            )

        self.assertEqual(mock_stream.call_count, 6)
        self.assertEqual(output["total_attempts"], 6)
        self.assertEqual(output["success_count"], 5)
        self.assertEqual(output["error_count"], 1)
        self.assertEqual(output["skipped_count"], 0)

        self.assertEqual(
            [
                (item["task_id"], item["repeat"], item["status"])
                for item in output["results"]
            ],
            [
                ("task_001", 1, "error"),
                ("task_002", 1, "success"),
                ("task_003", 1, "success"),
                ("task_001", 2, "success"),
                ("task_002", 2, "success"),
                ("task_003", 2, "success")
            ]
        )

if __name__ == "__main__":
    unittest.main(verbosity=2)
