import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from validate_results import validate_task_definitions
from codex_app_server import CodexAppServer


ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
BENCHMARK_VERSION = "2.1"

DEFAULT_CODEX_HOME = Path("C:/TrendScopeBenchmark/codex-home")
DEFAULT_WORKSPACE = Path("C:/TrendScopeBenchmark/workspace")
DEFAULT_CODEX_PATH = (
    Path.home()
    / "AppData"
    / "Local"
    / "Programs"
    / "OpenAI"
    / "Codex"
    / "bin"
    / "codex.exe"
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
                task.setdefault("task_id", task.get("id") or f"{path.stem}_{line_number:03d}")
                tasks.append(task)
    return tasks


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run selected TrendScope tasks through isolated Codex CLI."
    )
    parser.add_argument("--task-id", action="append", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument(
        "--reasoning-effort",
        choices=("low", "medium", "high", "xhigh", "max", "ultra"),
        default="medium",
    )
    parser.add_argument("--codex-path", default=None)
    parser.add_argument("--codex-home", default=str(DEFAULT_CODEX_HOME))
    parser.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument(
        "--confirm-run",
        action="store_true",
        help="Required before submitting any benchmark prompt.",
    )
    return parser.parse_args()


def resolve_codex_path(configured_path):
    if configured_path:
        path = Path(configured_path).expanduser()
        if path.is_file():
            return str(path)
        raise SystemExit(f"Codex CLI not found: {path}")

    discovered = shutil.which("codex")
    if discovered:
        return discovered

    if DEFAULT_CODEX_PATH.is_file():
        return str(DEFAULT_CODEX_PATH)

    raise SystemExit("Could not find codex.exe. Supply --codex-path.")


def prepare_isolation(codex_home, workspace):
    codex_home = Path(codex_home).expanduser().resolve()
    workspace = Path(workspace).expanduser().resolve()

    if not codex_home.is_dir():
        raise SystemExit(f"CODEX_HOME does not exist: {codex_home}")
    if not workspace.is_dir():
        raise SystemExit(f"Workspace does not exist: {workspace}")
    if codex_home == workspace:
        raise SystemExit("CODEX_HOME and workspace must be different.")

    for directory in (workspace, *workspace.parents):
        instructions = directory / "AGENTS.md"
        if instructions.is_file():
            raise SystemExit(
                f"AGENTS.md found in workspace ancestry: {instructions}"
            )

    existing = list(workspace.iterdir())
    if existing:
        names = ", ".join(item.name for item in existing[:10])
        raise SystemExit(
            f"Workspace must be empty before a run. Found: {names}"
        )

    temp_dir = codex_home / "tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    return codex_home, workspace, temp_dir


def make_child_environment(codex_home):
    env = os.environ.copy()
    env["CODEX_HOME"] = str(codex_home)
    return env


def get_agent_version(codex_path, env):
    try:
        result = subprocess.run(
            [codex_path, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
            env=env,
        )
    except Exception as exc:
        return None, str(exc)

    version = (result.stdout or "").strip()
    if result.returncode != 0 or not version:
        return None, (result.stderr or result.stdout or "Unknown version error").strip()
    return version, None


def verify_login(codex_path, env):
    try:
        result = subprocess.run(
            [codex_path, "login", "status"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
            env=env,
        )
    except Exception as exc:
        raise SystemExit(f"Could not verify isolated Codex login: {exc}")

    detail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
    if result.returncode != 0 or "logged in" not in detail.lower():
        raise SystemExit(
            "The isolated Codex home is not authenticated. Run "
            "`codex login` with the dedicated CODEX_HOME first.\n" + detail
        )
    return detail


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


def run_task(codex_path, workspace, temp_dir, env, task, model, timeout):
    try:
        prompt = get_task_prompt(task)
    except Exception as exc:
        return error_result(task, model, str(exc))

    output_path = temp_dir / f"last_message_{time.time_ns()}.txt"
    command = [
        codex_path,
        "exec",
        "--model", model,
        "--sandbox", "read-only",
        "--ephemeral",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--cd", str(workspace),
        "--output-last-message", str(output_path),
        "-",
    ]

    try:
        completed = subprocess.run(
            command,
            cwd=str(workspace),
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return error_result(
            task,
            model,
            f"Codex timed out after {timeout} seconds. No retry was attempted.",
        )
    except Exception as exc:
        return error_result(task, model, f"Codex invocation failed: {exc}")

    try:
        response = (
            output_path.read_text(encoding="utf-8").strip()
            if output_path.is_file()
            else ""
        )
    except Exception as exc:
        response = ""
        read_error = str(exc)
    else:
        read_error = None
    finally:
        try:
            output_path.unlink(missing_ok=True)
        except OSError:
            pass

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        if not detail:
            detail = f"Codex exited with code {completed.returncode}."
        return error_result(task, model, detail)

    if not response:
        return error_result(
            task,
            model,
            read_error or "Codex returned an empty final response.",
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
        "latency_seconds": None,
        "time_to_first_token_seconds": None,
        "generation_seconds": None,
        "generation_tokens_per_second": None,
    }



def run_task_app_server(
    codex_path, workspace, env, task, model, reasoning_effort, timeout
):
    try:
        prompt = get_task_prompt(task)
    except Exception as exc:
        return error_result(task, model, str(exc))

    command = [codex_path, "app-server", "--stdio"]
    server = None

    try:
        with CodexAppServer(command, workspace, env) as server:
            server.initialize(
                "trendscope_benchmark",
                "TrendScope Benchmark",
                BENCHMARK_VERSION,
                timeout=min(30, timeout),
            )

            thread_result = server.request(
                "thread/start",
                {
                    "model": model,

                    "cwd": str(workspace),
                    "approvalPolicy": "untrusted",
                    "sandbox": "read-only",
                    "ephemeral": True,
                    "environments": [],
                    "dynamicTools": [],
                },
                timeout=min(60, timeout),
            )

            returned_model = thread_result.get("model")
            if returned_model != model:
                raise RuntimeError(
                    f"Codex selected model {returned_model!r}, "
                    f"not requested model {model!r}."
                )


            expected_workspace = Path(workspace).resolve()
            returned_cwd = thread_result.get("cwd")
            thread_info = thread_result.get("thread")
            if not isinstance(thread_info, dict):
                raise RuntimeError("Codex thread/start returned no thread object.")

            thread_cwd = thread_info.get("cwd")
            if (
                not isinstance(returned_cwd, str)
                or Path(returned_cwd).resolve() != expected_workspace
                or not isinstance(thread_cwd, str)
                or Path(thread_cwd).resolve() != expected_workspace
            ):
                raise RuntimeError(
                    "Codex did not confirm the requested isolated workspace. "
                    f"Response cwd={returned_cwd!r}, "
                    f"thread cwd={thread_cwd!r}."
                )

            if thread_info.get("model") not in (None, model):
                raise RuntimeError(
                    f"Thread model mismatch: {thread_info.get('model')!r}."
                )
            if thread_info.get("ephemeral") is not True:
                raise RuntimeError("Codex did not confirm an ephemeral thread.")

            if thread_result.get("approvalPolicy") != "untrusted":
                raise RuntimeError(
                    "Codex did not confirm approval policy 'untrusted'."
                )

            sandbox = thread_result.get("sandbox")
            if (
                not isinstance(sandbox, dict)
                or sandbox.get("type") != "readOnly"
                or sandbox.get("networkAccess") is not False
            ):
                raise RuntimeError(
                    "Codex did not confirm read-only sandbox with "
                    "network access disabled: "
                    + repr(sandbox)
                )

            instruction_sources = thread_result.get("instructionSources")
            if not isinstance(instruction_sources, list):
                raise RuntimeError(
                    "Codex did not return a valid instructionSources list."
                )
            if instruction_sources:
                raise RuntimeError(
                    "Unexpected Codex instruction sources were loaded: "
                    + json.dumps(instruction_sources, ensure_ascii=False)
                )

            thread_info = thread_result.get("thread")
            if not isinstance(thread_info, dict) or not thread_info.get("id"):
                raise RuntimeError("Codex thread/start returned no thread ID.")

            thread_id = thread_info["id"]
            turn_request_started = time.monotonic()
            deadline = turn_request_started + timeout

            turn_result = server.request(
                "turn/start",
                {
                    "threadId": thread_id,
                    "effort": reasoning_effort,
                    "input": [{
                        "type": "text",
                        "text": prompt,
                        "text_elements": [],
                    }],
                    "sandboxPolicy": {
                        "type": "readOnly",
                        "networkAccess": False,
                    },
                    "environments": [],
                },
                timeout=max(0.001, deadline - time.monotonic()),
            )

            turn_info = turn_result.get("turn")
            if not isinstance(turn_info, dict) or not turn_info.get("id"):
                raise RuntimeError("Codex turn/start returned no turn ID.")

            turn_id = turn_info["id"]
            response_parts = []
            first_delta_at = None
            last_delta_at = None
            token_usage = None
            completed_turn = None
            server_error = None

            while completed_turn is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(
                        f"Codex timed out after {timeout} seconds. "
                        "No retry was attempted."
                    )

                event = server.next_event(remaining)
                method = event.get("method")
                params = event.get("params") or {}
                received_at = event.get(
                    "_received_monotonic", time.monotonic()
                )

                if params.get("threadId") != thread_id:
                    continue
                if params.get("turnId") not in (None, turn_id):
                    continue

                if method == "item/agentMessage/delta":
                    delta = params.get("delta")
                    if isinstance(delta, str) and delta:
                        if first_delta_at is None:
                            first_delta_at = received_at
                        last_delta_at = received_at
                        response_parts.append(delta)

                elif method == "thread/tokenUsage/updated":
                    usage = params.get("tokenUsage")
                    if isinstance(usage, dict):
                        token_usage = usage.get("last")

                elif method == "turn/completed":
                    completed_turn = params.get("turn")
                    if not isinstance(completed_turn, dict):
                        raise RuntimeError(
                            "Codex sent an invalid turn/completed notification."
                        )

                elif method == "error":
                    server_error = params.get("error") or params

            status = completed_turn.get("status")
            if status != "completed":
                turn_error = completed_turn.get("error") or server_error
                detail = (
                    turn_error.get("message")
                    if isinstance(turn_error, dict)
                    else str(turn_error or status)
                )
                raise RuntimeError(
                    f"Codex turn ended with status {status}: {detail}"
                )

            response = "".join(response_parts).strip()

            if not response:
                for item in completed_turn.get("items", []):
                    if (
                        isinstance(item, dict)
                        and item.get("type") == "agentMessage"
                        and isinstance(item.get("text"), str)
                    ):
                        response += item["text"]
                response = response.strip()

            if not response:
                raise RuntimeError(
                    "Codex completed the turn without a text response."
                )

            usage = token_usage if isinstance(token_usage, dict) else {}
            input_tokens = usage.get("inputTokens")
            output_tokens = usage.get("outputTokens")
            total_tokens = usage.get("totalTokens")

            generation_seconds = None
            if (
                first_delta_at is not None
                and last_delta_at is not None
                and last_delta_at > first_delta_at
            ):
                generation_seconds = last_delta_at - first_delta_at

            tokens_per_second = None
            if (
                isinstance(output_tokens, (int, float))
                and generation_seconds
                and generation_seconds > 0
            ):
                tokens_per_second = output_tokens / generation_seconds

            completed_at = time.monotonic()

            return {
                "task_id": task["task_id"],
                "category": task["category"],
                "repeat": 1,
                "status": "success",
                "model": model,
                "response": response,
                "reasoning_content": "",
                "finish_reason": status,
                "prompt_tokens": input_tokens,
                "completion_tokens": output_tokens,
                "total_tokens": total_tokens,
                "cached_input_tokens": usage.get("cachedInputTokens"),
                "cache_write_input_tokens": usage.get(
                    "cacheWriteInputTokens"
                ),
                "reasoning_output_tokens": usage.get(
                    "reasoningOutputTokens"
                ),
                "latency_seconds": completed_at - turn_request_started,
                "time_to_first_token_seconds": (
                    first_delta_at - turn_request_started
                    if first_delta_at is not None
                    else None
                ),
                "generation_seconds": generation_seconds,
                "generation_tokens_per_second": tokens_per_second,
                "latency_measurement": "client_observed_first_text_delta",
                "response_streaming_supported": first_delta_at is not None,
                "server_turn_duration_seconds": (
                    completed_turn.get("durationMs") / 1000
                    if isinstance(completed_turn.get("durationMs"), (int, float))
                    else None
                ),
            }

    except Exception as exc:
        detail = str(exc)
        if server is not None and server.stderr_lines:
            detail += "\nCodex stderr:\n" + "\n".join(server.stderr_lines)
        return error_result(task, model, detail)


def main():
    args = parse_args()

    if not args.confirm_run:
        raise SystemExit(
            "No prompt submitted. Explicit --confirm-run is required."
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
    unknown_ids = [item for item in args.task_id if item not in tasks_by_id]
    if unknown_ids:
        raise SystemExit("Unknown task ID(s): " + ", ".join(unknown_ids))

    selected_tasks = [tasks_by_id[item] for item in args.task_id]
    codex_path = resolve_codex_path(args.codex_path)
    codex_home, workspace, temp_dir = prepare_isolation(
        args.codex_home, args.workspace
    )
    env = make_child_environment(codex_home)

    agent_version, version_error = get_agent_version(codex_path, env)
    if not agent_version:
        raise SystemExit(f"Could not verify Codex version: {version_error}")

    login_status = verify_login(codex_path, env)

    print("Hosted-agent run configuration:")
    print("  Agent: Codex")
    print(f"  Version: {agent_version}")
    print(f"  Model: {args.model}")
    print(f"  Reasoning effort: {args.reasoning_effort}")
    print(f"  Selected tasks: {', '.join(args.task_id)}")
    print(f"  Invocation count: {len(selected_tasks)}")
    print(f"  CODEX_HOME: {codex_home}")
    print(f"  Workspace: {workspace}")
    print("  Protocol: App Server stdio JSONL")
    print("  Sandbox: read-only")
    print("  Approval policy: untrusted")
    print("  Network access: disabled")
    print("  Instruction sources: must be empty")
    print("  Sessions: ephemeral")
    print("  Automatic retries: disabled")
    print(f"  Login: {login_status}")

    results = []
    started = time.perf_counter()

    for index, task in enumerate(selected_tasks, 1):
        print(f"[{index}/{len(selected_tasks)}] {task['task_id']}: submitting once")
        result = run_task_app_server(
            codex_path, workspace, env,
            task, args.model, args.reasoning_effort, args.timeout,
        )
        results.append(result)
        print(f"  Result: {result['status']}")

    duration = round(time.perf_counter() - started, 2)
    output = {
        "benchmark_version": BENCHMARK_VERSION,
        "execution_type": "hosted_agent",
        "agent": "codex",
        "agent_version": agent_version,
        "selected_task_ids": args.task_id,
        "model": args.model,
        "reasoning_effort": args.reasoning_effort,
        "base_url": "official_cli:codex",
        "runtime_metadata": {
            "execution_type": "hosted_agent",
            "agent": "codex",
            "agent_version": agent_version,
            "cli_path": codex_path,
            "codex_home": str(codex_home),
            "workspace": str(workspace),
            "version_error": version_error,
            "protocol": "app_server_stdio_jsonl",
            "reasoning_effort": args.reasoning_effort,
        },
        "benchmark_request": {
            "timeout_seconds": args.timeout,
            "output_format": "streamed_text_deltas",
            "protocol": "app_server_stdio_jsonl",
            "reasoning_effort": args.reasoning_effort,
            "sandbox": "read-only",
            "approval_policy": "untrusted",
            "network_access": False,
            "instruction_sources_required": [],
            "environments": [],
            "dynamic_tools": [],
            "ephemeral": True,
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
