import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from validate_results import validate_task_definitions


ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
BENCHMARK_VERSION = "2.1"

MODEL_ID = "zai-glm-5-3-flash-vibe-free"
MODEL_LABEL = "GLM 5.3 Flash (Mistral Hosted)"

DISABLED_TOOLS = (
    "ask_user_question",
    "bash",
    "bash_log_file",
    "bash_output",
    "bash_sessions",
    "bash_stdin",
    "edit",
    "git_bash",
    "git_bash_log_file",
    "git_bash_output",
    "git_bash_sessions",
    "git_bash_stdin",
    "grep",
    "powershell",
    "powershell_log_file",
    "powershell_output",
    "powershell_sessions",
    "powershell_stdin",
    "read_file",
    "skill",
    "task",
    "todo",
    "web_fetch",
    "web_search",
    "write_file",
)


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                task = json.loads(line)
                task.setdefault("category", path.stem)
                task.setdefault(
                    "task_id",
                    task.get("id") or f"{path.stem}_{line_number:03d}",
                )
                tasks.append(task)
    return tasks


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run selected TrendScope tasks through Mistral Vibe."
    )
    parser.add_argument("--task-id", action="append", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--thinking", choices=("low", "high", "max"), default="low")
    parser.add_argument("--vibe-path", default=None)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument(
        "--confirm-run",
        action="store_true",
        help="Required before submitting any benchmark prompt.",
    )
    return parser.parse_args()


def resolve_vibe_path(configured_path):
    if configured_path:
        path = Path(configured_path).expanduser()
        if path.is_file():
            return str(path)
        raise SystemExit(f"Vibe CLI not found: {path}")

    discovered = shutil.which("vibe")
    if discovered:
        return discovered

    fallback = Path.home() / ".local" / "bin" / "vibe.exe"
    if fallback.is_file():
        return str(fallback)

    raise SystemExit("Could not find vibe.exe. Supply --vibe-path.")


def get_agent_version(vibe_path):
    try:
        result = subprocess.run(
            [vibe_path, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except Exception as exc:
        return None, str(exc)

    version = (result.stdout or "").strip()
    if result.returncode != 0 or not version:
        return None, (
            result.stderr or result.stdout or "Unknown version error"
        ).strip()
    return version, None


def get_task_prompt(task):
    prompt = task.get("prompt") or task.get("input") or task.get("question")

    if task.get("messages"):
        messages = task["messages"]
        if not isinstance(messages, list):
            raise ValueError("Task messages field must be a list.")
        prompt = "\n\n".join(
            str(message.get("content", ""))
            for message in messages
            if isinstance(message, dict)
        )

    if prompt is None:
        raise ValueError("Task has no prompt/input/question/messages field.")
    return str(prompt)


def error_result(task, model, message):
    return {
        "task_id": task["task_id"],
        "category": task["category"],
        "repeat": 1,
        "status": "error",
        "model": model,
        "error": message,
    }


def run_task(vibe_path, task, model, thinking, timeout):
    try:
        prompt = get_task_prompt(task)
    except Exception as exc:
        return error_result(task, model, str(exc))

    try:
        with tempfile.TemporaryDirectory(prefix="trendscope_vibe_") as temp:
            workspace = Path(temp)
            prompt_path = workspace / "prompt.txt"
            prompt_path.write_text(prompt, encoding="utf-8")

            command = [
                vibe_path,
                "--prompt-file", str(prompt_path),
                "--model", model,
                "--thinking", thinking,
                "--output", "text",
                "--time-limit", str(timeout),
                "--approval-policy", "ask",
            ]

            for tool in DISABLED_TOOLS:
                command.extend(["--disabled-tools", tool])

            started = time.perf_counter()
            try:
                completed = subprocess.run(
                    command,
                    cwd=str(workspace),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout + 15,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return error_result(
                    task,
                    model,
                    f"Vibe timed out after {timeout} seconds. No retry was attempted.",
                )

            latency = round(time.perf_counter() - started, 3)
            response = (completed.stdout or "").strip()

            if completed.returncode != 0:
                detail = (
                    completed.stderr or completed.stdout or ""
                ).strip()
                if not detail:
                    detail = f"Vibe exited with code {completed.returncode}."
                return error_result(task, model, detail)

            if not response:
                detail = (completed.stderr or "").strip()
                return error_result(
                    task,
                    model,
                    detail or "Vibe returned an empty final response.",
                )

            return {
                "task_id": task["task_id"],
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
                "latency_seconds": latency,
                "time_to_first_token_seconds": None,
                "generation_seconds": None,
                "generation_tokens_per_second": None,
            }

    except Exception as exc:
        return error_result(task, model, f"Vibe invocation failed: {exc}")


def main():
    args = parse_args()

    if not args.confirm_run:
        raise SystemExit(
            "No prompt submitted. Explicit --confirm-run is required."
        )
    if args.model != MODEL_ID:
        raise SystemExit(f"Only the approved model is permitted: {MODEL_ID}")
    if args.thinking not in ("low", "high", "max"):
        raise SystemExit("Thinking effort must be low, high, or max.")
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
    unknown_ids = [item for item in args.task_id if item not in tasks_by_id]
    if unknown_ids:
        raise SystemExit("Unknown task ID(s): " + ", ".join(unknown_ids))

    selected_tasks = [tasks_by_id[item] for item in args.task_id]
    vibe_path = resolve_vibe_path(args.vibe_path)

    agent_version, version_error = get_agent_version(vibe_path)
    if not agent_version:
        raise SystemExit(f"Could not verify Vibe version: {version_error}")

    print("Hosted-agent run configuration:")
    print("  Agent: Mistral Vibe")
    print(f"  Version: {agent_version}")
    print(f"  Model: {MODEL_ID}")
    print(f"  Thinking: {args.thinking}")
    print(f"  Selected tasks: {', '.join(args.task_id)}")
    print(f"  Invocation count: {len(selected_tasks)}")
    print("  Workspace: isolated temporary directory per task")
    print("  Built-in tools: explicitly disabled")
    print("  Approval policy: ask")
    print("  Automatic retries: disabled")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"run_hosted_{timestamp}_{time.time_ns()}.json"

    results = [
        {
            "task_id": task["task_id"],
            "category": task["category"],
            "repeat": 1,
            "status": "skipped",
            "model": args.model,
            "reason": "Task was not started before the run stopped.",
        }
        for task in selected_tasks
    ]

    started = time.perf_counter()
    run_state = "running"

    def build_output():
        return {
            "benchmark_version": BENCHMARK_VERSION,
            "execution_type": "hosted_agent",
            "agent": "mistral",
            "agent_version": agent_version,
            "selected_task_ids": args.task_id,
            "model": args.model,
            "thinking": args.thinking,
            "base_url": "official_cli:vibe",
            "runtime_metadata": {
                "execution_type": "hosted_agent",
                "agent": "mistral",
                "agent_version": agent_version,
                "cli_path": vibe_path,
                "version_error": version_error,
                "protocol": "headless_prompt_file",
                "disabled_tools": list(DISABLED_TOOLS),
                "thinking": args.thinking,
            },
            "benchmark_request": {
                "timeout_seconds": args.timeout,
                "output_format": "text",
                "protocol": "headless_prompt_file",
                "thinking": args.thinking,
                "approval_policy": "ask",
                "disabled_tools": list(DISABLED_TOOLS),
                "automatic_retries": False,
            },
            "task_count": len(selected_tasks),
            "repeat_count": 1,
            "duration_seconds": round(time.perf_counter() - started, 2),
            "total_attempts": len(results),
            "success_count": sum(r["status"] == "success" for r in results),
            "incomplete_count": sum(r["status"] == "incomplete" for r in results),
            "error_count": sum(r["status"] == "error" for r in results),
            "skipped_count": sum(r["status"] == "skipped" for r in results),
            "run_state": run_state,
            "completed_task_count": sum(
                r["status"] in ("success", "incomplete", "error")
                for r in results
            ),
            "results": results,
        }

    def save_checkpoint():
        temporary_path = output_path.with_suffix(".json.tmp")
        with temporary_path.open("w", encoding="utf-8") as handle:
            json.dump(build_output(), handle, ensure_ascii=False, indent=2)
            handle.flush()
        temporary_path.replace(output_path)

    save_checkpoint()
    print(f"Checkpoint file: {output_path}")

    try:
        for index, task in enumerate(selected_tasks):
            print(
                f"[{index + 1}/{len(selected_tasks)}] "
                f"{task['task_id']}: submitting once"
            )

            results[index] = error_result(
                task,
                args.model,
                "Invocation started, but no final result was recorded. "
                "The outcome is unknown; no automatic retry was attempted.",
            )
            save_checkpoint()

            result = run_task(
                vibe_path, task, args.model, args.thinking, args.timeout
            )
            results[index] = result
            save_checkpoint()
            print(f"  Result: {result['status']}")

    except KeyboardInterrupt:
        run_state = "interrupted"
        save_checkpoint()
        print()
        print("Interrupted. Checkpoint saved; no tasks were retried.")
        print(f"Results saved to: {output_path}")
        return

    run_state = "completed"
    save_checkpoint()

    output = build_output()
    print()
    print(
        f"Finished: {output['success_count']} succeeded, "
        f"{output['error_count']} failed, "
        f"{output['skipped_count']} skipped."
    )
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()
