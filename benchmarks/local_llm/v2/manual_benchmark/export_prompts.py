import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
OUT = ROOT / "manual_benchmark"
PROMPTS = OUT / "prompts"
RESPONSES = OUT / "responses"

tasks = []
seen = set()

for path in sorted(TASKS_DIR.glob("*.jsonl")):
    with path.open("r", encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            src = json.loads(line)
            tid = src.get("task_id") or src.get("id") or f"{path.stem}_{n:03d}"
            if tid in seen:
                raise ValueError(f"Duplicate task ID: {tid}")
            seen.add(tid)
            tasks.append({
                "task_id": tid,
                "category": src.get("category", path.stem),
                "title": src["title"],
                "prompt": src["prompt"],
            })

if not tasks:
    raise RuntimeError("No tasks found")

PROMPTS.mkdir(parents=True, exist_ok=True)
RESPONSES.mkdir(parents=True, exist_ok=True)

package = {
    "benchmark": "TrendScope",
    "benchmark_version": "2.1",
    "execution_type": "web_chat",
    "task_count": len(tasks),
    "tasks": tasks,
}

(PROMPTS / "trendscope_75_tasks.json").write_text(
    json.dumps(package, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

parts = [
    "TRENDSCOPE WEB-CHAT BENCHMARK",
    f"Benchmark version: 2.1",
    f"Task count: {len(tasks)}",
    "",
    "Answer every task independently. Preserve each task_id.",
    "Do not omit or combine tasks.",
    "",
]

for task in tasks:
    parts.extend([
        "=" * 78,
        f"TASK ID: {task['task_id']}",
        f"CATEGORY: {task['category']}",
        f"TITLE: {task['title']}",
        "-" * 78,
        task["prompt"],
        "",
    ])

(PROMPTS / "trendscope_75_tasks.txt").write_text(
    "\n".join(parts), encoding="utf-8"
)

for slug, provider in {
    "gpt": "OpenAI",
    "claude": "Anthropic",
    "gemini": "Google",
    "mistral": "Mistral",
}.items():
    template = {
        "provider": provider,
        "model": "",
        "benchmark_version": "2.1",
        "responses": [
            {"task_id": t["task_id"], "response": ""}
            for t in tasks
        ],
    }
    (RESPONSES / f"{slug}_response_template.json").write_text(
        json.dumps(template, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

print("PROMPT EXPORT COMPLETE")
print("Tasks:", len(tasks))
print("Prompt files:", PROMPTS)
print("Response templates:", RESPONSES)
print("Expected answers and scoring rubrics were excluded.")