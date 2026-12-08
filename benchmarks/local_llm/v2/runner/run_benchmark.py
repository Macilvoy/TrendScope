import json
import os
import time
import urllib.request
import urllib.error
import subprocess
import shlex
import ctypes
import threading
from pathlib import Path


try:
    from validate_results import validate_task_definitions
except ImportError:
    from runner.validate_results import validate_task_definitions

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "benchmark.json"
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"


def load_json(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def request_json(url, api_key, timeout=30):
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def request_text(url, api_key, timeout=30):
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8")



def capture_launch_metadata():
    metadata = {"process_id": None, "executable": None, "settings": {}, "error": None}

    powershell = (
        "Get-CimInstance Win32_Process -Filter \"Name = 'llama-server.exe'\" "
        "| Select-Object -First 1 ProcessId, ExecutablePath, CommandLine "
        "| ConvertTo-Json -Compress"
    )

    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", powershell],
            capture_output=True, text=True, timeout=15, check=True
        )
        process = json.loads(result.stdout) if result.stdout.strip() else None
        if not process:
            raise RuntimeError("llama-server.exe process not found.")

        metadata["process_id"] = process.get("ProcessId")
        metadata["executable"] = process.get("ExecutablePath")

        command_line = process.get("CommandLine") or ""
        tokens = [token.strip('"') for token in shlex.split(command_line, posix=False)]

        value_flags = {
            "-m": "model_path",
            "--model": "model_path",
            "--model-draft": "draft_model_path",
            "-c": "context_size",
            "--ctx-size": "context_size",
            "--parallel": "parallel_slots",
            "--flash-attn": "flash_attention",
            "--cache-type-k": "cache_type_k",
            "--cache-type-v": "cache_type_v",
            "--batch-size": "batch_size",
            "-b": "batch_size",
            "--ubatch-size": "ubatch_size",
            "-ub": "ubatch_size",
            "--threads": "threads",
            "-t": "threads",
            "--threads-batch": "threads_batch",
            "-tb": "threads_batch",
            "--split-mode": "split_mode",
            "--tensor-split": "tensor_split",
            "--n-gpu-layers": "gpu_layers",
            "-ngl": "gpu_layers",
            "--fit": "fit",
            "--fit-ctx": "fit_context",
            "--fit-target": "fit_target",
            "--spec-type": "speculative_type",
            "--spec-draft-n-max": "speculative_max_draft_tokens",
            "--spec-ngram-mod-n-match": "speculative_ngram_n_match",
            "--spec-ngram-mod-n-min": "speculative_ngram_n_min",
            "--spec-ngram-mod-n-max": "speculative_ngram_n_max",
            "--reasoning": "reasoning",
            "--video-fps": "video_fps",
        }

        boolean_flags = {
            "--mmap": ("mmap", True),
            "--no-mmap": ("mmap", False),
            "--mlock": ("mlock", True),
            "--no-mlock": ("mlock", False),
            "--kv-unified": ("kv_unified", True),
            "--no-context-shift": ("context_shift", False),
        }

        settings = {}
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if token in boolean_flags:
                key, value = boolean_flags[token]
                settings[key] = value
            elif token.startswith("--") and "=" in token:
                flag, value = token.split("=", 1)
                if flag in value_flags:
                    settings[value_flags[flag]] = value
            elif token in value_flags and i + 1 < len(tokens):
                next_value = tokens[i + 1]
                if not next_value.startswith("-"):
                    settings[value_flags[token]] = next_value
                    i += 1
            i += 1

        metadata["settings"] = settings

    except Exception as exc:
        metadata["error"] = str(exc)

    return metadata


def capture_hardware_metadata():
    metadata = {"gpu": None, "cpu": None, "system_memory": None, "errors": {}}

    try:
        result = subprocess.run(
            [
                "powershell.exe", "-NoProfile", "-Command",
                "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores, NumberOfLogicalProcessors; "
                "$os = Get-CimInstance Win32_OperatingSystem; "
                "[PSCustomObject]@{cpu=$cpu; total_ram_kb=$os.TotalVisibleMemorySize; free_ram_kb=$os.FreePhysicalMemory} "
                "| ConvertTo-Json -Compress -Depth 3"
            ],
            capture_output=True, text=True, timeout=15, check=True
        )
        system = json.loads(result.stdout)
        cpu = system.get("cpu") or {}
        metadata["cpu"] = {
            "name": cpu.get("Name"),
            "cores": cpu.get("NumberOfCores"),
            "logical_processors": cpu.get("NumberOfLogicalProcessors"),
        }

        total_kb = system.get("total_ram_kb")
        free_kb = system.get("free_ram_kb")
        metadata["system_memory"] = {
            "total_gb": round(total_kb / 1024 / 1024, 2) if total_kb is not None else None,
            "free_gb": round(free_kb / 1024 / 1024, 2) if free_kb is not None else None,
        }
    except Exception as exc:
        metadata["errors"]["system"] = str(exc)

    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True, text=True, timeout=15, check=True
        )
        gpus = []
        for line in result.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) >= 4:
                gpus.append({
                    "name": parts[0],
                    "memory_total_mib": float(parts[1]),
                    "memory_used_mib": float(parts[2]),
                    "utilization_percent": float(parts[3]),
                })
        metadata["gpu"] = gpus
    except Exception as exc:
        metadata["errors"]["gpu"] = str(exc)

    return metadata


def start_process_memory_monitor(process_id):
    state = {
        "peak_working_set_bytes": None,
        "peak_working_set_gb": None,
        "sample_count": 0,
        "measurement_method": "windows_process_working_set_sampled_during_benchmark",
        "sample_interval_seconds": 0.5,
        "error": None,
    }
    stop_event = threading.Event()

    def monitor():
        handle = None
        try:
            if os.name != "nt":
                raise RuntimeError("Process memory sampling currently requires Windows.")
            if not process_id:
                raise RuntimeError("Server process ID unavailable.")

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)

            kernel32.OpenProcess.argtypes = [
                ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong
            ]
            kernel32.OpenProcess.restype = ctypes.c_void_p
            kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel32.CloseHandle.restype = ctypes.c_int

            class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.c_ulong),
                    ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                    ("PrivateUsage", ctypes.c_size_t),
                ]

            psapi.GetProcessMemoryInfo.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
                ctypes.c_ulong,
            ]
            psapi.GetProcessMemoryInfo.restype = ctypes.c_int

            access = 0x0400 | 0x0010
            handle = kernel32.OpenProcess(access, False, int(process_id))
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())

            while not stop_event.is_set():
                counters = PROCESS_MEMORY_COUNTERS_EX()
                counters.cb = ctypes.sizeof(counters)

                if not psapi.GetProcessMemoryInfo(
                    handle, ctypes.byref(counters), counters.cb
                ):
                    raise ctypes.WinError(ctypes.get_last_error())

                current_bytes = int(counters.WorkingSetSize)
                previous_peak = state["peak_working_set_bytes"] or 0
                state["peak_working_set_bytes"] = max(
                    previous_peak, current_bytes
                )
                state["sample_count"] += 1
                stop_event.wait(0.5)

        except Exception as exc:
            state["error"] = str(exc)
        finally:
            if handle:
                kernel32.CloseHandle(handle)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()

    def stop():
        stop_event.set()
        thread.join(timeout=5)
        peak_bytes = state["peak_working_set_bytes"]
        if peak_bytes is not None:
            state["peak_working_set_gb"] = round(
                peak_bytes / (1024 ** 3), 3
            )
        if thread.is_alive() and not state["error"]:
            state["error"] = "Memory monitor did not stop cleanly."
        return state

    return stop


def capture_runtime_metadata(base_url, api_key):
    server_url = base_url.removesuffix("/v1").rstrip("/")
    metadata = {
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "props": None,
        "slots": None,
        "metrics": None,
        "launch": capture_launch_metadata(),
        "hardware": capture_hardware_metadata(),
        "errors": {}
    }

    try:
        props = request_json(f"{server_url}/props", api_key)
        defaults = props.get("default_generation_settings") or {}
        params = defaults.get("params") or {}

        metadata["props"] = {
            "model_alias": props.get("model_alias"),
            "model_path": props.get("model_path"),
            "model_ftype": props.get("model_ftype"),
            "server_build": props.get("build_info"),
            "default_context_size": defaults.get("n_ctx"),
            "total_slots": props.get("total_slots"),
            "modalities": props.get("modalities"),
            "default_temperature": params.get("temperature"),
            "default_max_tokens": params.get("max_tokens"),
            "speculative_default": params.get("speculative.types")
        }
    except Exception as exc:
        metadata["errors"]["props"] = str(exc)

    try:
        slots_response = request_json(f"{server_url}/slots", api_key)
        if isinstance(slots_response, list):
            slots = slots_response
            reported_count = len(slots)
        elif isinstance(slots_response, dict):
            slots = slots_response.get("value", [])
            reported_count = slots_response.get("Count", len(slots))
        else:
            raise TypeError(f"Unexpected /slots response: {type(slots_response).__name__}")

        metadata["slots"] = {
            "reported_count": reported_count,
            "context_sizes": sorted({
                slot.get("n_ctx") for slot in slots
                if slot.get("n_ctx") is not None
            }),
            "speculative_slots": sum(
                slot.get("speculative") is True for slot in slots
            ),
            "processing_slots": sum(
                slot.get("is_processing") is True for slot in slots
            )
        }
    except Exception as exc:
        metadata["errors"]["slots"] = str(exc)

    try:
        metrics_text = request_text(f"{server_url}/metrics", api_key)
        metrics = {}
        for line in metrics_text.splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[0].startswith("llamacpp:"):
                try:
                    metrics[parts[0].split(":", 1)[1]] = float(parts[1])
                except ValueError:
                    continue
        metadata["metrics"] = metrics
    except Exception as exc:
        metadata["errors"]["metrics"] = str(exc)

    return metadata


def request_stream(url, api_key, payload, timeout=300):
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, headers=headers)

    content_parts = []
    reasoning_parts = []
    usage = {}
    finish_reason = None
    first_token_at = None
    started = time.perf_counter()

    with urllib.request.urlopen(req, timeout=timeout) as response:
        while True:
            line = response.readline()
            if not line:
                break

            line = line.decode("utf-8").strip()
            if not line or not line.startswith("data:"):
                continue

            data_line = line[5:].strip()
            if data_line == "[DONE]":
                break

            event = json.loads(data_line)
            if event.get("usage"):
                usage = event["usage"]

            choices = event.get("choices") or []
            if not choices:
                continue

            choice = choices[0]
            delta = choice.get("delta") or {}
            content = delta.get("content") or ""
            reasoning = delta.get("reasoning_content") or ""

            if isinstance(content, str) and content:
                content_parts.append(content)
            if isinstance(reasoning, str) and reasoning:
                reasoning_parts.append(reasoning)

            if (content or reasoning) and first_token_at is None:
                first_token_at = time.perf_counter()

            if choice.get("finish_reason") is not None:
                finish_reason = choice["finish_reason"]

    finished = time.perf_counter()

    return {
        "content": "".join(content_parts),
        "reasoning": "".join(reasoning_parts),
        "usage": usage,
        "finish_reason": finish_reason,
        "latency_seconds": finished - started,
        "time_to_first_token_seconds": (
            first_token_at - started if first_token_at is not None else None
        ),
        "generation_seconds": (
            finished - first_token_at if first_token_at is not None else None
        ),
    }


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8-sig") as f:
            for line_number, line in enumerate(f, 1):
                if not line.strip():
                    continue

                task = json.loads(line)
                task.setdefault("category", path.stem)
                task.setdefault("task_id", task.get("id") or f"{path.stem}_{line_number:03d}")
                tasks.append(task)

    return tasks


def validate_tasks_before_run(tasks):
    errors = validate_task_definitions(tasks)
    if errors:
        print(f"TASK VALIDATION FAILED: {len(errors)} issue(s)")
        for error in errors:
            print(f" - {error}")
        raise SystemExit(1)


def main():
    config = load_json(CONFIG_PATH)

    tasks = load_tasks()
    validate_tasks_before_run(tasks)
    print(f"Task integrity passed. Loaded {len(tasks)} v2 tasks.")

    api_key_env = config.get("api_key_env")
    api_key = os.getenv(api_key_env) if api_key_env else None

    base_url = config["base_url"].rstrip("/")
    timeout = config["request"].get("timeout_seconds", 300)

    print("Connecting to Unsloth Studio...")
    models = request_json(f"{base_url}/models", api_key)
    available_models = models.get("data", [])

    if not available_models:
        raise SystemExit("No models returned by /models.")

    model_id = config.get("model", "auto")
    if model_id == "auto":
        model_id = available_models[0]["id"]

    print(f"Loaded model: {model_id}")
    runtime_metadata = capture_runtime_metadata(base_url, api_key)
    runtime_metrics_before = runtime_metadata.get("metrics")

    print(
        "Runtime metadata: "
        f"{'captured' if runtime_metadata.get('props') else 'partially unavailable'}"
    )

    repeats = max(1, int(config["execution"].get("repeats", 1)))
    continue_on_error = config["execution"].get("continue_on_error", True)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    total_runs = len(tasks) * repeats
    run_index = 0
    benchmark_started = time.perf_counter()
    memory_monitor_stop = start_process_memory_monitor(
        (runtime_metadata.get("launch") or {}).get("process_id")
    )

    for repeat in range(1, repeats + 1):
        for task in tasks:
            run_index += 1
            task_id = task["task_id"]
            category = task["category"]
            prompt = task.get("prompt") or task.get("input") or task.get("question")

            if prompt is None and not task.get("messages"):
                results.append({
                    "task_id": task_id,
                    "category": category,
                    "repeat": repeat,
                    "status": "error",
                    "error": "Task has no prompt/input/question/messages field."
                })
                print(f"[{run_index}/{total_runs}] {task_id}: missing prompt")
                continue

            messages = task.get("messages")
            if not messages:
                messages = [{"role": "user", "content": str(prompt)}]

            payload = {
                "model": model_id,
                "messages": messages,
                "temperature": config["request"].get("temperature", 0),
                "max_tokens": config["request"].get("max_tokens", 512),
                "stream": True,
                "stream_options": {"include_usage": True}
            }

            try:
                streamed = request_stream(
                    f"{base_url}/chat/completions",
                    api_key,
                    payload,
                    timeout=timeout
                )

                usage = streamed["usage"]
                completion_tokens = usage.get("completion_tokens", 0)
                prompt_tokens = usage.get("prompt_tokens", 0)
                generation_seconds = streamed["generation_seconds"]
                ttft = streamed["time_to_first_token_seconds"]

                generation_tps = (
                    completion_tokens / generation_seconds
                    if generation_seconds and generation_seconds > 0
                    else None
                )

                status = (
                    "incomplete"
                    if streamed["finish_reason"] == "length"
                    else "success"
                )

                results.append({
                    "task_id": task_id,
                    "category": category,
                    "repeat": repeat,
                    "status": status,
                    "model": model_id,
                    "response": streamed["content"],
                    "reasoning_content": streamed["reasoning"],
                    "finish_reason": streamed["finish_reason"],
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": usage.get("total_tokens", 0),
                    "latency_seconds": round(streamed["latency_seconds"], 4),
                    "time_to_first_token_seconds": (
                        round(ttft, 4) if ttft is not None else None
                    ),
                    "generation_seconds": (
                        round(generation_seconds, 4)
                        if generation_seconds is not None else None
                    ),
                    "generation_tokens_per_second": (
                        round(generation_tps, 2)
                        if generation_tps is not None else None
                    )
                })

                print(
                    f"[{run_index}/{total_runs}] {task_id} "
                    f"(repeat {repeat}): "
                    f"{status}, {streamed['latency_seconds']:.2f}s, "
                    f"{completion_tokens} tokens"
                )

            except Exception as exc:
                error_detail = str(exc)
                if isinstance(exc, urllib.error.HTTPError):
                    try:
                        error_detail += f" | Response: {exc.read().decode('utf-8', errors='replace')}"
                    except Exception:
                        pass

                results.append({
                    "task_id": task_id,
                    "category": category,
                    "repeat": repeat,
                    "status": "error",
                    "error": error_detail
                })
                print(f"[{run_index}/{total_runs}] {task_id}: ERROR - {error_detail}")

                if not continue_on_error:
                    break

        if not continue_on_error and any(
            result["status"] == "error" for result in results
        ):
            break

    recorded_pairs = {
        (result["task_id"], result["repeat"])
        for result in results
    }

    for repeat in range(1, repeats + 1):
        for task in tasks:
            pair = (task["task_id"], repeat)

            if pair not in recorded_pairs:
                results.append({
                    "task_id": task["task_id"],
                    "category": task["category"],
                    "repeat": repeat,
                    "status": "skipped",
                    "reason": (
                        "Not attempted because an earlier task failed "
                        "and continue_on_error is false."
                    )
                })

    process_memory = memory_monitor_stop()
    benchmark_duration_seconds = round(
        time.perf_counter() - benchmark_started, 2
    )

    runtime_metrics_after = capture_runtime_metadata(base_url, api_key).get("metrics")

    runtime_metrics_delta = None
    if runtime_metrics_before is not None and runtime_metrics_after is not None:
        counter_metrics = {
            "prompt_tokens_total",
            "prompt_tokens_cached_total",
            "prompt_seconds_total",
            "tokens_predicted_total",
            "tokens_predicted_seconds_total",
            "n_decode_total",
            "spec_decode_num_draft_tokens_total",
            "spec_decode_num_accepted_tokens_total",
            "spec_decode_num_drafts_total",
        }
        runtime_metrics_delta = {
            key: runtime_metrics_after[key] - (runtime_metrics_before.get(key) or 0)
            for key in counter_metrics
            if key in runtime_metrics_after
            and isinstance(runtime_metrics_after[key], (int, float))
        }

    speculative_acceptance_rate = None
    if runtime_metrics_delta is not None:
        drafted = runtime_metrics_delta.get("spec_decode_num_draft_tokens_total")
        accepted = runtime_metrics_delta.get("spec_decode_num_accepted_tokens_total")
        if drafted is not None and accepted is not None and drafted > 0:
            speculative_acceptance_rate = round(accepted / drafted * 100, 2)

    runtime_metrics_derived = {
        "speculative_acceptance_rate_percent": speculative_acceptance_rate
    }

    request_cfg = config.get("request") or {}

    output = {
        "benchmark_version": config.get("benchmark_version", "2.1"),
        "model": model_id,
        "base_url": base_url,
        "runtime_metadata": runtime_metadata,
        "process_memory": process_memory,
        "runtime_metrics_before": runtime_metrics_before,
        "runtime_metrics_after": runtime_metrics_after,
        "runtime_metrics_delta": runtime_metrics_delta,
        "runtime_metrics_derived": runtime_metrics_derived,
        "benchmark_request": {
            "temperature": request_cfg.get("temperature"),
            "max_tokens": request_cfg.get("max_tokens"),
            "timeout_seconds": timeout,
        },
        "task_count": len(tasks),
        "repeat_count": repeats,
        "duration_seconds": benchmark_duration_seconds,
        "total_attempts": len(results),
        "success_count": sum(r["status"] == "success" for r in results),
        "incomplete_count": sum(r["status"] == "incomplete" for r in results),
        "error_count": sum(r["status"] == "error" for r in results),
        "skipped_count": sum(r["status"] == "skipped" for r in results),
        "results": results,
    }

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    unique_id = time.time_ns()
    output_path = RESULTS_DIR / f"run_{timestamp}_{unique_id}.json"

    with output_path.open("x", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print()
    print(
        f"Finished: {output['success_count']} succeeded, "
        f"{output['incomplete_count']} incomplete, "
        f"{output['error_count']} failed, "
        f"{output['skipped_count']} skipped."
    )
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()