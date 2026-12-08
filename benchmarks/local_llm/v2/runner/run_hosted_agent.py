import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from validate_results import validate_task_definitions
from antigravity_metadata import snapshot_conversations, recover_metrics


ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
BENCHMARK_VERSION = "2.1"
DEFAULT_AGY_PATH = Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue

                task = json.loads(line)
                task.setdefault("category", path.stem)
                task.setdefault("task_id", task.get("id") or f"{path.stem}_{line_number:03d}")
                tasks.append(task)

    return tasks


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run explicitly selected TrendScope tasks through Antigravity CLI."
    )
    parser.add_argument(
        "--task-id",
        action="append",
        required=True,
        help="Task ID to run. Repeat this option to select additional tasks.",
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Exact Antigravity model ID, for example gemini-4-hydrogen-high.",
    )
    parser.add_argument(
        "--effort",
        choices=("low", "medium", "high", "xhigh", "max"),
        default="high",
    )
    parser.add_argument(
        "--agy-path",
        default=None,
        help="Optional path to agy.exe. Defaults to PATH or the standard Windows install.",
    )
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument(
        "--confirm-run",
        action="store_true",
        help="Required confirmation before any quota-consuming prompt is submitted.",
    )
    return parser.parse_args()


def resolve_agy_path(configured_path):
    if configured_path:
        path = Path(configured_path).expanduser()
        if path.is_file():
            return str(path)
        raise SystemExit(f"Antigravity CLI not found: {path}")

    discovered = shutil.which("agy")
    if discovered:
        return discovered

    if DEFAULT_AGY_PATH.is_file():
        return str(DEFAULT_AGY_PATH)

    raise SystemExit(
        "Could not find agy.exe. Supply --agy-path or add agy to PATH."
    )


def get_agent_version(agy_path):
    try:
        result = subprocess.run(
            [agy_path, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except Exception as exc:
        return None, f"Could not read Antigravity version: {exc}"

    version = (result.stdout or "").strip()
    if result.returncode != 0 or not version:
        detail = (result.stderr or result.stdout or "Unknown version error").strip()
        return None, detail

    return version, None


def run_task(agy_path, task, model, effort, timeout):
    task_id = task["task_id"]
    prompt = task.get("prompt") or task.get("input") or task.get("question")

    if prompt is None and not task.get("messages"):
        return {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
            "status": "error",
            "model": model,
            "error": "Task has no prompt/input/question/messages field.",
        }

    if task.get("messages"):
        messages = task["messages"]
        if not isinstance(messages, list):
            return {
                "task_id": task_id,
                "category": task["category"],
                "repeat": 1,
                "status": "error",
                "model": model,
                "error": "Task messages field must be a list.",
            }
        prompt = "\n\n".join(
            str(message.get("content", ""))
            for message in messages
            if isinstance(message, dict)
        )

    command = [
        agy_path,
        "--print",
        str(prompt),
        "--model",
        model,
        "--effort",
        effort,
        "--output-format",
        "text",
        "--disable-slash-commands",
        "--sandbox",
    ]

    # Read-only snapshot for correlating this invocation with its transcript.
    metadata_snapshot = snapshot_conversations()

    try:
        completed = subprocess.run(
            command,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
            "status": "error",
            "model": model,
            "error": f"Antigravity CLI timed out after {timeout} seconds. No retry was attempted.",
        }
    except Exception as exc:
        return {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
            "status": "error",
            "model": model,
            "error": f"Antigravity CLI invocation failed: {exc}",
        }

    response = (completed.stdout or "").strip()

    if completed.returncode != 0:
        detail = (completed.stderr or response or "").strip()
        if not detail:
            detail = f"Antigravity CLI exited with code {completed.returncode}."
        return {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
            "status": "error",
            "model": model,
            "error": detail,
        }

    if not response:
        detail = (completed.stderr or "").strip()
        if not detail:
            detail = "Antigravity CLI returned an empty response."
        return {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
            "status": "error",
            "model": model,
            "error": detail,
        }

    result = {
        "task_id": task_id,
        "category": task["category"],
        "repeat": 1,
        "status": "success",
        "model": model,
        "response": response,
        "reasoning_content": "",
        "finish_reason": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "latency_seconds": None,
        "time_to_first_token_seconds": None,
        "generation_seconds": None,
        "generation_tokens_per_second": None,
    }

    # Recover only metadata tied to this exact prompt and requested model.
    result.update(recover_metrics(metadata_snapshot, str(prompt), model))
    return result


def main():
    args = parse_args()

    if not args.confirm_run:
        raise SystemExit(
            "No prompt was submitted. Re-run with --confirm-run only when "
            "you explicitly approve the selected task IDs."
        )

    if args.timeout < 1:
        raise SystemExit("--timeout must be a positive integer.")

    if len(args.task_id) != len(set(args.task_id)):
        raise SystemExit("Duplicate --task-id values are not allowed.")

    all_tasks = load_tasks()
    if not all_tasks:
        raise SystemExit("No benchmark task definitions were found.")

    task_errors = validate_task_definitions(all_tasks)
    if task_errors:
        raise SystemExit(
            "Invalid benchmark task definitions:\n- "
            + "\n- ".join(task_errors)
        )

    tasks_by_id = {task["task_id"]: task for task in all_tasks}
    unknown_ids = [task_id for task_id in args.task_id if task_id not in tasks_by_id]
    if unknown_ids:
        raise SystemExit("Unknown task ID(s): " + ", ".join(unknown_ids))

    selected_tasks = [tasks_by_id[task_id] for task_id in args.task_id]

    agy_path = resolve_agy_path(args.agy_path)
    agent_version, version_error = get_agent_version(agy_path)

    print("Hosted-agent run configuration:")
    print(f"  Agent: Antigravity")
    print(f"  Version: {agent_version or 'unavailable'}")
    print(f"  Model: {args.model}")
    print(f"  Effort: {args.effort}")
    print(f"  Selected tasks: {', '.join(args.task_id)}")
    print(f"  Invocation count: {len(selected_tasks)}")
    print("  Automatic retries: disabled")

    if version_error:
        print(f"  Version note: {version_error}")

    results = []
    started = time.perf_counter()

    for index, task in enumerate(selected_tasks, 1):
        print(f"[{index}/{len(selected_tasks)}] {task['task_id']}: submitting once")
        result = run_task(
            agy_path,
            task,
            args.model,
            args.effort,
            args.timeout,
        )
        results.append(result)
        print(f"  Result: {result['status']}")

    duration = round(time.perf_counter() - started, 2)

    output = {
        "benchmark_version": BENCHMARK_VERSION,
        "execution_type": "hosted_agent",
        "agent": "antigravity",
        "agent_version": agent_version,
        "selected_task_ids": args.task_id,
        "model": args.model,
        "base_url": "official_cli:agy",
        "runtime_metadata": {
            "execution_type": "hosted_agent",
            "agent": "antigravity",
            "agent_version": agent_version,
            "cli_path": agy_path,
            "version_error": version_error,
        },
        "benchmark_request": {
            "effort": args.effort,
            "timeout_seconds": args.timeout,
            "output_format": "text",
            "sandbox": True,
            "automatic_retries": False,
        },
        "task_count": len(selected_tasks),
        "repeat_count": 1,
        "duration_seconds": duration,
        "total_attempts": len(results),
        "success_count": sum(r["status"] == "success" for r in results),
        "incomplete_count": sum(r["status"] == "incomplete" for r in results),
        "error_count": sum(r["status"] == "error" for r in results),
        "skipped_count": sum(r["status"] == "skipped" for r in results),
        "results": results,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"run_hosted_{timestamp}_{time.time_ns()}.json"

    with output_path.open("x", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)

    print()
    print(
        f"Finished: {output['success_count']} succeeded, "
        f"{output['error_count']} failed."
    )
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()
