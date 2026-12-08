import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORER = ROOT / "runner" / "score_results.py"
TASKS = ROOT / "tasks" / "memory.jsonl"
BACKUP = SCORER.with_name("score_results.py.bak_mem007_final")

source = SCORER.read_text(encoding="utf-8")

if "def check_mem007_requirements_preferences" in source:
    raise SystemExit("STOP: MEM-007 helper already exists.")

if 'if evaluator == "agent010_tool_plan":' not in source:
    raise SystemExit("STOP: AGENT-010 dispatch branch not found.")

marker = "def evaluate(task, result):"
if source.count(marker) != 1:
    raise SystemExit("STOP: evaluate insertion point is not unique.")

helper = '''def check_mem007_requirements_preferences(response, task):
    text = extract_json_payload(response)
    try:
        actual = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        return False, f"Invalid JSON: {exc}"

    expected = task["expected"]
    if not isinstance(actual, dict) or set(actual) != set(expected):
        return False, "JSON keys do not match the required schema."

    if actual["mandatory_requirements"] != expected["mandatory_requirements"]:
        return False, "Mandatory requirements differ from the expected wording or order."

    if actual["preferred_technologies"] != expected["preferred_technologies"]:
        return False, "Preferred technologies differ from the expected values or order."

    accepted_themes = {
        "a dark dashboard theme",
        "dark dashboard theme",
        "dark",
    }
    if actual["preferred_theme"] not in accepted_themes:
        return False, "Preferred theme does not express the requested dark dashboard theme."

    return True, "Requirements and technologies match; equivalent theme wording accepted."


'''

dispatch_old = '    if evaluator == "agent010_tool_plan":'
dispatch_new = '''    if evaluator == "mem007_requirements_preferences":
        passed, detail = check_mem007_requirements_preferences(response, task)
        score = 100 if passed else 0
        details = [detail]
    elif evaluator == "agent010_tool_plan":'''

if source.count(dispatch_old) != 1:
    raise SystemExit("STOP: AGENT-010 dispatch insertion point is not unique.")

shutil.copy2(SCORER, BACKUP)

source = source.replace(marker, helper + marker, 1)
source = source.replace(dispatch_old, dispatch_new, 1)
SCORER.write_text(source, encoding="utf-8")

try:
    import py_compile
    py_compile.compile(str(SCORER), doraise=True)
except Exception:
    shutil.copy2(BACKUP, SCORER)
    raise

task_lines = TASKS.read_text(encoding="utf-8").splitlines()
matches = 0

for index, line in enumerate(task_lines):
    task = json.loads(line)
    if task.get("id") == "MEM-007":
        task["evaluator"] = "mem007_requirements_preferences"
        task_lines[index] = json.dumps(task, ensure_ascii=False)
        matches += 1

if matches != 1:
    shutil.copy2(BACKUP, SCORER)
    raise SystemExit(f"STOP: expected one MEM-007 task, found {matches}.")

TASKS.write_text("\n".join(task_lines) + "\n", encoding="utf-8")

print("PATCH COMPLETE")
print("SCORER BACKUP:", BACKUP.exists())
print("HELPER:", "def check_mem007_requirements_preferences" in source)
print("DISPATCH:", 'if evaluator == "mem007_requirements_preferences":' in source)
print("AGENT-010 PRESERVED:", "def check_agent010_tool_plan" in source)
print("TASK UPDATED: MEM-007")