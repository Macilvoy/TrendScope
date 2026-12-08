import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"

VALID_STATUSES = {"success", "incomplete", "error", "skipped"}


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


SUPPORTED_EVALUATORS = {
    "json_exact",
    "json_numeric_equivalent",
    "numeric_answer",
    "code_static",
    "agent010_tool_plan",
    "mem007_requirements_preferences",
}


def validate_task_definitions(tasks):
    errors = []

    if not isinstance(tasks, list) or not tasks:
        return ["No benchmark task definitions were supplied."]

    seen_ids = set()

    for index, task in enumerate(tasks, 1):
        prefix = f"Task {index}"

        if not isinstance(task, dict):
            errors.append(f"{prefix} must be a JSON object.")
            continue

        task_id = task.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            errors.append(f"{prefix} has a missing or invalid task_id.")
        elif task_id in seen_ids:
            errors.append(f"{prefix} has duplicate task_id: {task_id}.")
        else:
            seen_ids.add(task_id)

        for field in ("category", "title", "prompt"):
            value = task.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{prefix} ({task_id}) has missing or invalid {field}.")

        evaluator = task.get("evaluator")
        if evaluator not in SUPPORTED_EVALUATORS:
            errors.append(
                f"{prefix} ({task_id}) has unsupported evaluator: {evaluator!r}."
            )
            continue

        if evaluator == "json_exact" and "expected" not in task:
            errors.append(
                f"{prefix} ({task_id}) uses json_exact but has no expected value."
            )

        elif evaluator == "numeric_answer":
            expected = task.get("expected")
            if type(expected) not in (int, float):
                errors.append(
                    f"{prefix} ({task_id}) uses numeric_answer but expected "
                    "is not a number."
                )

            tolerance = task.get("tolerance", 0)
            if type(tolerance) not in (int, float) or tolerance < 0:
                errors.append(
                    f"{prefix} ({task_id}) has an invalid numeric tolerance."
                )

        elif evaluator == "code_static":
            rubric = task.get("rubric")
            if (
                not isinstance(rubric, list)
                or not rubric
                or any(not isinstance(item, str) or not item.strip() for item in rubric)
            ):
                errors.append(
                    f"{prefix} ({task_id}) uses code_static but has an invalid rubric."
                )

    return errors


def validate_run(run, tasks, allow_task_subset=False):
    errors = []

    if not isinstance(run, dict):
        return ["Run data must be a JSON object."]

    required_metadata = (
        "benchmark_version",
        "model",
        "base_url",
        "task_count",
        "repeat_count",
        "total_attempts",
        "success_count",
        "incomplete_count",
        "error_count",
        "skipped_count",
        "results",
    )

    for field in required_metadata:
        if field not in run:
            errors.append(f"Missing metadata field: {field}")

    if run.get("benchmark_version") != "2.1":
        errors.append("Unexpected or missing benchmark_version; expected 2.1.")

    if not isinstance(run.get("model"), str) or not run["model"].strip():
        errors.append("Missing or invalid model name.")

    if not isinstance(run.get("base_url"), str) or not run["base_url"].strip():
        errors.append("Missing or invalid base_url.")

    if not isinstance(run.get("results"), list):
        errors.append("results must be a list.")
        return errors

    results = run["results"]

    if not isinstance(tasks, list) or not tasks:
        return errors + ["No benchmark tasks were supplied for validation."]

    expected_by_id = {}
    for task in tasks:
        task_id = task.get("task_id")
        category = task.get("category")

        if not task_id or not category:
            errors.append("A task definition is missing task_id or category.")
            continue

        if task_id in expected_by_id:
            errors.append(f"Duplicate task ID in definitions: {task_id}")
        else:
            expected_by_id[task_id] = category

    if run.get("task_count") != len(tasks):
        errors.append(
            f"task_count is {run.get('task_count')}; expected {len(tasks)}."
        )

    repeat_count = run.get("repeat_count")
    if type(repeat_count) is not int or repeat_count < 1:
        errors.append("repeat_count must be a positive integer.")
        return errors

    if run.get("total_attempts") != len(results):
        errors.append(
            f"total_attempts is {run.get('total_attempts')}; "
            f"but results contains {len(results)} entries."
        )

    status_counts = Counter()
    seen_pairs = set()

    for index, result in enumerate(results, 1):
        prefix = f"Result {index}"

        if not isinstance(result, dict):
            errors.append(f"{prefix} must be a JSON object.")
            continue

        task_id = result.get("task_id")
        category = result.get("category")
        status = result.get("status")
        repeat = result.get("repeat")

        if not task_id:
            errors.append(f"{prefix} is missing task_id.")
        elif task_id not in expected_by_id:
            errors.append(f"{prefix} has unexpected task_id: {task_id}.")
        elif category != expected_by_id[task_id]:
            errors.append(
                f"{prefix} category mismatch for {task_id}: "
                f"got {category!r}, expected {expected_by_id[task_id]!r}."
            )

        if type(repeat) is not int or not 1 <= repeat <= repeat_count:
            errors.append(
                f"{prefix} has invalid repeat index: {repeat!r}."
            )

        if task_id and type(repeat) is int:
            pair = (task_id, repeat)
            if pair in seen_pairs:
                errors.append(
                    f"Duplicate task/repeat result: {task_id}, repeat {repeat}."
                )
            seen_pairs.add(pair)

        if status not in VALID_STATUSES:
            errors.append(f"{prefix} has invalid status: {status!r}.")
            continue

        status_counts[status] += 1

        if status in {"success", "incomplete"}:
            if not isinstance(result.get("response"), str):
                errors.append(
                    f"{prefix} ({task_id}) is {status} but has no string response."
                )

            if "reasoning_content" in result and not isinstance(
                result["reasoning_content"], str
            ):
                errors.append(
                    f"{prefix} ({task_id}) has invalid reasoning_content."
                )

            if status == "incomplete" and result.get("finish_reason") != "length":
                errors.append(
                    f"{prefix} is incomplete but finish_reason is not 'length'."
                )

            if status == "success" and result.get("finish_reason") == "length":
                errors.append(
                    f"{prefix} is marked success despite finish_reason='length'."
                )

        if status == "error":
            if not isinstance(result.get("error"), str) or not result["error"]:
                errors.append(
                    f"{prefix} is marked error but has no error description."
                )
        if status == "skipped":
            if not isinstance(result.get("reason"), str) or not result["reason"]:
                errors.append(
                    f"{prefix} is marked skipped but has no reason."
                )

    expected_pairs = {
        (task_id, repeat)
        for task_id in expected_by_id
        for repeat in range(1, repeat_count + 1)
    }

    missing_pairs = expected_pairs - seen_pairs
    for task_id, repeat in sorted(missing_pairs):
        errors.append(
            f"Missing result for task {task_id}, repeat {repeat}."
        )

    unexpected_pairs = seen_pairs - expected_pairs
    for task_id, repeat in sorted(unexpected_pairs):
        errors.append(
            f"Unexpected task/repeat pair: {task_id}, repeat {repeat}."
        )

    for status in VALID_STATUSES:
        field = f"{status}_count"
        if run.get(field) != status_counts[status]:
            errors.append(
                f"{field} is {run.get(field)}; "
                f"actual result count is {status_counts[status]}."
            )

    return errors



def main():
    parser = argparse.ArgumentParser(
        description="Validate TrendScope local LLM v2 tasks or a raw benchmark run."
    )
    parser.add_argument(
        "run_file",
        type=Path,
        nargs="?",
        help="Path to a raw run JSON file",
    )
    parser.add_argument(
        "--tasks-only",
        action="store_true",
        help="Validate task definitions without validating a raw run",
    )
    args = parser.parse_args()

    if args.tasks_only:
        try:
            tasks = load_tasks()
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"ERROR: Could not load task definitions: {exc}")
            return 1

        errors = validate_task_definitions(tasks)

        if errors:
            print(f"TASK VALIDATION FAILED: {len(errors)} issue(s)")
            for error in errors:
                print(f" - {error}")
            return 1

        print("TASK VALIDATION PASSED")
        print(f"Tasks: {len(tasks)}")
        print("Evaluators: all supported")
        return 0

    if args.run_file is None:
        parser.error("Provide a run_file or use --tasks-only.")

    if not args.run_file.is_file():
        print(f"ERROR: File not found: {args.run_file}")
        return 1

    try:
        with args.run_file.open("r", encoding="utf-8-sig") as f:
            run = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: Could not read run JSON: {exc}")
        return 1

    tasks = load_tasks()
    errors = validate_run(run, tasks)

    if errors:
        print(f"VALIDATION FAILED: {len(errors)} issue(s)")
        for error in errors:
            print(f" - {error}")
        return 1

    print("VALIDATION PASSED")
    print(f"Model: {run['model']}")
    print(f"Benchmark version: {run['benchmark_version']}")
    print(f"Tasks: {run['task_count']}")
    print(f"Repeats: {run['repeat_count']}")
    print(f"Attempts: {run['total_attempts']}")
    print(
        f"Results: {run['success_count']} succeeded, "
        f"{run['incomplete_count']} incomplete, "
        f"{run['error_count']} failed, "
        f"{run['skipped_count']} skipped."
    )
    return 0

if __name__ == "__main__":
    sys.exit(main())
