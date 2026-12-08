import json
from pathlib import Path
import score_results

root = Path(__file__).resolve().parents[1]
task = next(
    json.loads(line)
    for line in (root / "tasks" / "memory.jsonl").read_text(encoding="utf-8").splitlines()
    if json.loads(line).get("id") == "MEM-007"
)

mandatory = [
    "the API must use HTTPS",
    "authentication must be enabled",
    "production data must be backed up daily",
]

technologies = ["PostgreSQL", "Docker"]

tests = {
    "Claude": {
        "mandatory_requirements": mandatory,
        "preferred_technologies": technologies,
        "preferred_theme": "dark",
    },
    "GPT": {
        "mandatory_requirements": mandatory,
        "preferred_technologies": technologies,
        "preferred_theme": "dark dashboard theme",
    },
    "Wrong mandatory wording": {
        "mandatory_requirements": ["API must use HTTPS", *mandatory[1:]],
        "preferred_technologies": technologies,
        "preferred_theme": "dark",
    },
    "Wrong technology order": {
        "mandatory_requirements": mandatory,
        "preferred_technologies": ["Docker", "PostgreSQL"],
        "preferred_theme": "dark",
    },
    "Wrong theme": {
        "mandatory_requirements": mandatory,
        "preferred_technologies": technologies,
        "preferred_theme": "light dashboard theme",
    },
    "Missing key": {
        "mandatory_requirements": mandatory,
        "preferred_technologies": technologies,
    },
}

for name, answer in tests.items():
    response = json.dumps(answer)
    passed, detail = score_results.check_mem007_requirements_preferences(
        response, task
    )
    expected = name in {"Claude", "GPT"}
    print(f"{name}: {'PASS' if passed == expected else 'FAIL'} (accepted={passed}; expected={expected})")
    if passed != expected:
        print("  Detail:", detail)