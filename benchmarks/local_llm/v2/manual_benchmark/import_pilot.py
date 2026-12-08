import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESPONSES_DIR = ROOT / "manual_benchmark" / "responses"
OUTPUT_DIR = ROOT / "manual_benchmark" / "imported_runs"

PILOTS = {
    "gpt": ("OpenAI", "gpt_pilot.json", "GPT web chat"),
    "claude": ("Anthropic", "claude_pilot.json", "Claude web chat"),
    "gemini": ("Google", "gemini_pilot.json", "Gemini web chat"),
    "mistral": ("Mistral", "mistral_pilot.json", "Mistral web chat"),
}

tasks = {}
for path in sorted(TASKS_DIR.glob("*.jsonl")):
    with path.open("r", encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                task = json.loads(line)
                tasks[task["id"]] = task

if "JSON-001" not in tasks:
    raise RuntimeError("JSON-001 was not found in the task catalogue")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

for slug, (provider, filename, model_label) in PILOTS.items():
    response_path = RESPONSES_DIR / filename
    if not response_path.is_file():
        raise FileNotFoundError(response_path)

    response = response_path.read_text(encoding="utf-8-sig")
    if not response.strip():
        raise ValueError(f"{filename} is empty")

    # Verify that the saved answer is valid JSON, without changing its text.
    json.loads(response)

    results = []
    for task_id, task in tasks.items():
        result = {
            "task_id": task_id,
            "category": task["category"],
            "repeat": 1,
        }

        if task_id == "JSON-001":
            result.update({
                "status": "success",
                "response": response,
                "finish_reason": "stop",
            })
        else:
            result.update({
                "status": "skipped",
                "reason": "Not included in the one-task manual web-chat pilot.",
            })

        results.append(result)

    run = {
        "benchmark_version": "2.1",
        "model": model_label,
        "base_url": "manual_web_chat",
        "execution_type": "web_chat",
        "runtime_metadata": {
            "provider": provider,
            "source": "manual_web_chat_pilot",
        },
        "task_count": len(tasks),
        "repeat_count": 1,
        "total_attempts": len(results),
        "success_count": 1,
        "incomplete_count": 0,
        "error_count": 0,
        "skipped_count": len(results) - 1,
        "results": results,
    }

    output_path = OUTPUT_DIR / f"run_webchat_{slug}_pilot_{timestamp}.json"
    output_path.write_text(
        json.dumps(run, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Created: {output_path.name}")

print(f"\nPilot import complete. Tasks per run: {len(tasks)}")
print(f"Output directory: {OUTPUT_DIR}")