from pathlib import Path
import json
import os
import sys
import time
import statistics
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "benchmark.json"
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"


def load_json(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def request_json(url, api_key, payload=None, timeout=30):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {api_key}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def request_stream(url, api_key, payload, timeout=300):
    """Read an OpenAI-compatible SSE chat completion stream."""
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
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
    generation_seconds = (
        finished - first_token_at if first_token_at is not None else None
    )

    return {
        "content": "".join(content_parts),
        "reasoning": "".join(reasoning_parts),
        "usage": usage,
        "finish_reason": finish_reason,
        "latency_seconds": finished - started,
        "time_to_first_token_seconds": (
            first_token_at - started if first_token_at is not None else None
        ),
        "generation_seconds": generation_seconds,
    }


def load_tasks():
    tasks = []
    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8") as f:
            for line_number, line in enumerate(f, 1):
                if not line.strip():
                    continue
                task = json.loads(line.lstrip("\uFEFF"))
                task.setdefault("category", path.stem)
                task.setdefault("task_id", f"{path.stem}_{line_number:03d}")
                tasks.append(task)
    return tasks


def main():
    config = load_json(CONFIG_PATH)
    api_key = os.getenv(config["api_key_env"])
    if not api_key:
        raise SystemExit(
            f"Missing API key environment variable: {config['api_key_env']}"
        )

    base_url = config["base_url"].rstrip("/")
    timeout = config["request"].get("timeout_seconds", 300)

    print("Connecting to Unsloth Studio...")
    models = request_json(f"{base_url}/models", api_key, timeout=30)
    available_models = models.get("data", [])
    if not available_models:
        raise SystemExit("No models returned by /models.")

    model_id = config.get("model", "auto")
    if model_id == "auto":
        model_id = available_models[0]["id"]

    print(f"Loaded model: {model_id}")

    tasks = load_tasks()
    print(f"Loaded {len(tasks)} tasks.")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []

    for index, task in enumerate(tasks, 1):
        task_id = task["task_id"]
        category = task["category"]
        prompt = task.get("prompt") or task.get("input") or task.get("question")
        if prompt is None:
            results.append({
                "task_id": task_id,
                "category": category,
                "status": "error",
                "error": "Task has no prompt/input/question field."
            })
            print(f"[{index}/{len(tasks)}] {task_id}: missing prompt")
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

        started = time.perf_counter()
        try:
            streamed = request_stream(
                f"{base_url}/chat/completions",
                api_key,
                payload,
                timeout=timeout
            )
            elapsed = streamed["latency_seconds"]
            content = streamed["content"]
            reasoning = streamed["reasoning"]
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

            results.append({
                "task_id": task_id,
                "category": category,
                "status": "incomplete" if streamed["finish_reason"] == "length" else "success",
                "model": model_id,
                "response": content,
                "reasoning_content": reasoning,
                "finish_reason": streamed["finish_reason"],
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": usage.get("total_tokens", 0),
                "latency_seconds": round(elapsed, 4),
                "time_to_first_token_seconds": (
                    round(ttft, 4) if ttft is not None else None
                ),
                "generation_seconds": (
                    round(generation_seconds, 4)
                    if generation_seconds is not None else None
                ),
                "generation_tokens_per_second": (
                    round(generation_tps, 3)
                    if generation_tps is not None else None
                ),
                "raw_usage": usage
            })
            if ttft is not None and generation_tps is not None:
                print(
                    f"[{index}/{len(tasks)}] {task_id}: "
                    f"{elapsed:.2f}s total, TTFT {ttft:.2f}s, "
                    f"{completion_tokens} tokens, {generation_tps:.2f} tok/s"
                )
            else:
                print(
                    f"[{index}/{len(tasks)}] {task_id}: "
                    f"{elapsed:.2f}s total, {completion_tokens} tokens"
                )
        except Exception as exc:
            results.append({
                "task_id": task_id,
                "category": category,
                "status": "error",
                "error": str(exc)
            })
            print(f"[{index}/{len(tasks)}] {task_id}: ERROR — {exc}")
            if not config["execution"].get("continue_on_error", True):
                break

    output = {
        "model": model_id,
        "base_url": base_url,
        "task_count": len(tasks),
        "success_count": sum(r["status"] == "success" for r in results),
        "incomplete_count": sum(r["status"] == "incomplete" for r in results),
        "error_count": sum(r["status"] == "error" for r in results),
        "results": results
    }

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"run_{timestamp}.json"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print()
    print(f"Finished: {output['success_count']} succeeded, "
          f"{output['incomplete_count']} incomplete, "
          f"{output['error_count']} failed.")
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()

