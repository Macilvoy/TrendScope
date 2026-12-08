
import argparse
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESPONSES_DIR = ROOT / "manual_benchmark" / "responses"
OUTPUT_DIR = ROOT / "manual_benchmark" / "imported_runs"

INPUTS = {
    "gpt": ("OpenAI", "gpt_responses.json", "GPT web chat"),
    "claude": ("Anthropic", "claude_responses.json", "Claude web chat"),
    "gemini": ("Google", "gemini_responses.json", "Gemini web chat"),
    "mistral": ("Mistral", "mistral_responses.json", "Mistral web chat"),
    "qwen": ("Qwen", "qwen_responses.json", "Qwen web chat"),
    "deepseek": ("Deepseek", "deepseek_responses.json", "DeepSeek web chat"),
    "qwen37": ("Qwen", "qwen37_responses.json", "Qwen 3.7 Plus Web"),
    "qwencoder": ("Qwen", "qwencoder_responses.json", "Qwen Coder Web"),
}


def load_tasks():
    tasks = {}

    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8-sig") as file:
            for line in file:
                if not line.strip():
                    continue

                task = json.loads(line)
                task_id = task["id"]

                if task_id in tasks:
                    raise ValueError(f"Duplicate task ID: {task_id}")

                tasks[task_id] = task

    if not tasks:
        raise RuntimeError("No tasks found.")

    return tasks


def load_response_file(provider, filename, model_label, tasks):
    path = RESPONSES_DIR / filename

    if not path.is_file():
        raise FileNotFoundError(f"Missing response file: {path}")

    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)

    if data.get("provider") != provider:
        raise ValueError(
            f"{filename}: expected provider {provider!r}, "
            f"got {data.get('provider')!r}"
        )

    if data.get("benchmark_version") != "2.1":
        raise ValueError(f"{filename}: benchmark_version must be 2.1")

    model = data.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError(f"{filename}: fill in the actual model name.")

    responses = data.get("responses")
    if not isinstance(responses, list):
        raise ValueError(f"{filename}: responses must be a list.")

    response_map = {}

    for item in responses:
        if not isinstance(item, dict):
            raise ValueError(f"{filename}: invalid response entry.")

        task_id = item.get("task_id")
        answer = item.get("response", "")

        if not isinstance(task_id, str) or task_id not in tasks:
            raise ValueError(f"{filename}: unknown task ID {task_id!r}")

        if task_id in response_map:
            raise ValueError(f"{filename}: duplicate task ID {task_id}")

        if not isinstance(answer, str):
            raise ValueError(
                f"{filename}: response for {task_id} must be text."
            )

        response_map[task_id] = answer

    completed_count = sum(
        1 for answer in response_map.values() if answer.strip()
    )


    results = []

    for task_id, task in tasks.items():
        answer = response_map.get(task_id, "")

        result = {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
        }

        if answer.strip():
            result.update({
                "status": "success",
                "response": answer,
                "finish_reason": "stop",
            })
        else:
            result.update({
                "status": "skipped",
                "reason": "No answer supplied in the current partial import.",
            })

        results.append(result)

    skipped_count = len(results) - completed_count

    return {
        "benchmark_version": "2.1",
        "model": model.strip(),
        "base_url": "manual_web_chat",
        "execution_type": "web_chat",
        "runtime_metadata": {
            "provider": provider,
            "source": "manual_web_chat",
            "model_label": model_label,
        },
        "task_count": len(tasks),
        "repeat_count": 1,
        "total_attempts": len(results),
        "success_count": completed_count,
        "incomplete_count": 0,
        "error_count": 0,
        "skipped_count": skipped_count,
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--models", nargs="+", choices=sorted(INPUTS),
        help="Import only the selected provider slugs."
    )
    args = parser.parse_args()
    selected = args.models or list(INPUTS)

    tasks = load_tasks()

    if len(tasks) != 75:
        raise RuntimeError(
            f"Expected 75 tasks, found {len(tasks)}. "
            "Check the task catalogue."
        )

    # Validate all four files before creating any output.
    runs = {}

    for slug in selected:
        provider, filename, model_label = INPUTS[slug]
        runs[slug] = load_response_file(
            provider, filename, model_label, tasks
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for slug, run in runs.items():
        output = OUTPUT_DIR / f"run_webchat_{slug}_{timestamp}.json"

        if output.exists():
            raise FileExistsError(output)

        output.write_text(
            json.dumps(run, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        print(
            f"Created: {output.name} | "
            f"{run['model']} | "
            f"Completed: {run['success_count']}/75 | "
            f"Skipped: {run['skipped_count']}"
        )

    print("\nPartial import complete.")
    print(f"Tasks per model: {len(tasks)}")
    print(f"Models imported: {len(runs)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
