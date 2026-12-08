import argparse
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"


def load_tasks():
    tasks = {}
    for path in TASKS_DIR.glob("*.jsonl"):
        with path.open("r", encoding="utf-8-sig") as f:
            for line in f:
                if line.strip():
                    task = json.loads(line.lstrip("\ufeff"))
                    tasks[task["category"]] = task
    return tasks


def strip_fences(text):
    text = text.strip()
    match = re.fullmatch(
        r"```(?:[a-zA-Z0-9_+-]+)?\s*(.*?)\s*```",
        text,
        re.DOTALL
    )
    return match.group(1).strip() if match else text


def same_json_value(actual, expected):
    return (
        type(actual) is type(expected)
        and (
            all(
                type(actual[k]) is type(expected[k])
                and same_json_value(actual[k], expected[k])
                for k in expected
            )
            if isinstance(expected, dict) and isinstance(actual, dict)
            else (
                len(actual) == len(expected)
                and all(
                    same_json_value(a, b)
                    for a, b in zip(actual, expected)
                )
                if isinstance(expected, list) and isinstance(actual, list)
                else actual == expected
            )
        )
    )


def check_json(response, task):
    try:
        actual = json.loads(strip_fences(response))
    except (ValueError, TypeError):
        return False, "Response is not valid JSON."

    passed = same_json_value(actual, task["expected"])
    return passed, "JSON matches expected value." if passed else "JSON differs from expected value."


def check_numeric(response, task):
    numbers = re.findall(
        r"(?<![A-Za-z_])[-+]?(?:\d+(?:\.\d*)?|\.\d+)",
        response.replace(",", "")
    )
    if not numbers:
        return False, "No numeric answer found."

    actual = float(numbers[-1])
    expected = float(task["expected"])
    tolerance = float(task.get("tolerance", 0))
    passed = abs(actual - expected) <= tolerance
    return passed, f"Final number: {actual}; expected: {expected}."



def check_tool_selection(response, task):
    try:
        actual = json.loads(strip_fences(response))
    except (ValueError, TypeError):
        return False, "Response is not valid tool-call JSON."

    expected_name = task["expected_tool"]
    expected_args = task.get("expected_arguments", {})

    passed = (
        isinstance(actual, dict)
        and expected_name in (
            actual.get("name"),
            actual.get("tool_name"),
            actual.get("tool")
        )
        and actual.get("arguments") == expected_args
    )

    return passed, (
        f"Selected {expected_name} with expected arguments."
        if passed else
        f"Expected {expected_name} with arguments {expected_args}."
    )


def check_code_executable(response):
    source = strip_fences(response)

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return 0, [f"Invalid Python syntax: {exc}"]

    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return 0, ["Expected one function definition and no other top-level code."]

    fn = tree.body[0]

    if fn.name != "even_numbers":
        return 0, ["Function must be named even_numbers."]

    if (
        len(fn.args.args) != 1
        or fn.args.args[0].arg != "values"
        or fn.args.posonlyargs
        or fn.args.kwonlyargs
        or fn.args.vararg
        or fn.args.kwarg
        or fn.args.defaults
        or fn.args.kw_defaults
    ):
        return 0, ["Function must accept exactly one argument named values."]

    # Only allow a simple, auditable list-comprehension implementation.
    # Generated code is never allowed unrestricted access to Python builtins.
    allowed_nodes = (
        ast.FunctionDef, ast.arguments, ast.arg, ast.Return,
        ast.ListComp, ast.comprehension,
        ast.Name, ast.Load, ast.Store,
        ast.BinOp, ast.Mod, ast.Constant,
        ast.Compare, ast.Eq, ast.NotEq, ast.Is, ast.IsNot,
        ast.BoolOp, ast.And, ast.Or,
        ast.UnaryOp, ast.Not,
        ast.Call
    )

    if any(not isinstance(node, allowed_nodes) for node in ast.walk(fn)):
        return 0, ["Implementation uses unsupported or unsafe Python syntax."]

    returned = fn.body[0].value if (
        len(fn.body) == 1 and isinstance(fn.body[0], ast.Return)
    ) else None

    if not isinstance(returned, ast.ListComp):
        return 0, ["Expected a list comprehension returned by the function."]

    if len(returned.generators) != 1:
        return 0, ["Expected one iteration over the input list."]

    gen = returned.generators[0]

    if (
        not isinstance(gen.target, ast.Name)
        or not isinstance(gen.iter, ast.Name)
        or gen.iter.id != "values"
        or not isinstance(returned.elt, ast.Name)
        or returned.elt.id != gen.target.id
        or not gen.ifs
    ):
        return 0, ["Expected filtering of values while preserving their order."]

    variable = gen.target.id
    allowed_names = {
        "even_numbers", "values", variable,
        "type", "isinstance", "int", "bool"
    }

    if any(
        isinstance(node, ast.Name) and node.id not in allowed_names
        for node in ast.walk(fn)
    ):
        return 0, ["Implementation references unsupported names."]

    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            if (
                not isinstance(node.func, ast.Name)
                or node.func.id not in ("type", "isinstance")
                or node.keywords
            ):
                return 0, ["Implementation contains an unsupported function call."]

    safe_builtins = {
        "type": type,
        "isinstance": isinstance,
        "int": int,
        "bool": bool
    }

    namespace = {}
    try:
        exec(
            compile(tree, "<benchmark-code>", "exec"),
            {"__builtins__": safe_builtins},
            namespace
        )
        function = namespace["even_numbers"]
    except Exception as exc:
        return 0, [f"Could not load generated function: {exc}"]

    test_cases = [
        ("integer filtering and order",
         [0, 1, 2, -3, -4, 5],
         [0, 2, -4]),
        ("excludes floats",
         [2.0, 4.0, 3.0, 0, -2.0],
         [0]),
        ("excludes booleans",
         [True, False, 1, 2],
         [1, 2]),
        ("empty input",
         [],
         [])
    ]

    details = []
    all_passed = True

    for label, values, expected in test_cases:
        original = values.copy()

        try:
            actual = function(values)
            correct = (
                type(actual) is list
                and actual is not values
                and len(actual) == len(expected)
                and all(
                    type(a) is type(e) and a == e
                    for a, e in zip(actual, expected)
                )
                and values == original
            )
        except Exception as exc:
            correct = False
            details.append(f"{label}: FAIL ({type(exc).__name__}: {exc})")
            all_passed = False
            continue

        details.append(f"{label}: {'PASS' if correct else 'FAIL'}")
        all_passed = all_passed and correct

    score = round(
        100 * sum(
            "PASS" in detail
            for detail in details
        ) / len(details)
    )
    return score, details

def check_keyword_rubric(response, task):
    text = response.lower()
    groups = task["keyword_groups"]
    details = []
    passed = 0

    for index, group in enumerate(groups, start=1):
        matched = [term for term in group if term in text]
        ok = bool(matched)
        passed += int(ok)
        details.append(
            f"Criterion {index}: {'PASS' if ok else 'FAIL'}"
            + (f" ({', '.join(matched)})" if matched else "")
        )

    score = round(100 * passed / len(groups))
    return score, details




def check_trendscope_rubric(response, task):
    text = response.lower()
    groups = task["keyword_groups"]
    details = []
    passed = 0

    for index, group in enumerate(groups, start=1):
        if index != 7:
            matched = [term for term in group if term in text]
            ok = bool(matched)
        else:
            # First accept the original explicit rubric phrases.
            matched = [term for term in group if term in text]
            ok = bool(matched)

            # Also recognize a semantic explanation:
            # successful scheduling does not guarantee successful collection.
            if not ok:
                has_success_context = bool(
                    re.search(
                        r"(scheduler|scheduled job|scheduled collector|job)"
                        r".{0,100}(success|successful|completed|executed)"
                        r"|(success|successful|completed|executed)"
                        r".{0,100}(scheduler|scheduled job|collector|job)"
                        r"|\b(success|successful) status\b",
                        text
                    )
                )

                has_collection_problem = bool(
                    re.search(
                        r"\b(zero|no|empty|missing|drop\w*|discard\w*|"
                        r"reject\w*|malformed|invalid|fail\w*)\b"
                        r".{0,100}\b(observation\w*|record\w*|data|"
                        r"collection|payload|schema|validation)\b"
                        r"|\b(observation\w*|record\w*|data|collection|"
                        r"payload|schema|validation)\b"
                        r".{0,100}\b(zero|no|empty|missing|drop\w*|"
                        r"discard\w*|reject\w*|malformed|invalid|fail\w*)\b",
                        text
                    )
                )

                has_contrast = bool(
                    re.search(
                        r"\b(but|however|yet|although|despite|"
                        r"even with|even if|can still|may still|"
                        r"does not|doesn't|not necessarily|without)\b",
                        text
                    )
                )

                ok = (
                    has_success_context
                    and has_collection_problem
                    and has_contrast
                )

                if ok:
                    matched = ["semantic scheduler/collection distinction"]

        passed += int(ok)
        details.append(
            f"Criterion {index}: {'PASS' if ok else 'FAIL'}"
            + (f" ({', '.join(matched)})" if matched else "")
        )

    score = round(100 * passed / len(groups))
    return score, details



def evaluate(task, result):
    if result.get("finish_reason") == "length" or result.get("status") == "incomplete":
        return {
            "status": "incomplete",
            "score": None,
            "details": [
                "Generation reached its token limit; final response is incomplete."
            ]
        }

    if result.get("status") != "success":
        return {
            "status": "request_failed",
            "score": None,
            "details": ["Benchmark request failed."]
        }

    response = result.get("response") or ""
    evaluator = task.get("evaluator")

    if evaluator == "json_exact":
        passed, detail = check_json(response, task)
        score = task.get("max_score", 100) if passed else 0
        return {
            "status": "passed" if passed else "failed",
            "score": score,
            "details": [detail]
        }

    if evaluator == "numeric_answer":
        passed, detail = check_numeric(response, task)
        score = task.get("max_score", 100) if passed else 0
        return {
            "status": "passed" if passed else "failed",
            "score": score,
            "details": [detail]
        }

    if evaluator == "tool_selection":
        passed, detail = check_tool_selection(response, task)
        score = task.get("max_score", 100) if passed else 0
        return {
            "status": "passed" if passed else "failed",
            "score": score,
            "details": [detail]
        }

    if evaluator == "code_static":
        score, details = check_code_executable(response)
        return {
            "status": "passed" if score == 100 else "failed",
            "score": score,
            "details": details,
            "evaluation_note": (
                "Restricted execution tests; only a safe list-comprehension "
                "subset and limited builtins are permitted."
            )
        }

    if evaluator == "keyword_rubric":
        if task.get("category") == "trendscope":
            score, details = check_trendscope_rubric(response, task)
            note = "Keyword checks with a semantic scheduler/collection distinction check."
        else:
            score, details = check_keyword_rubric(response, task)
            note = "Keyword coverage heuristic; not a semantic quality judgment."

        return {
            "status": "passed" if score == 100 else "partial" if score else "failed",
            "score": score,
            "details": details,
            "evaluation_note": note
        }

    return {
        "status": "unsupported_evaluator",
        "score": None,
        "details": [f"Unknown evaluator: {evaluator}"]
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("result_file", nargs="?")
    args = parser.parse_args()

    if args.result_file:
        result_path = Path(args.result_file)
    else:
        files = sorted(
            RESULTS_DIR.glob("run_*.json"),
            key=lambda p: p.stat().st_mtime
        )
        if not files:
            raise SystemExit("No benchmark result files found.")
        result_path = files[-1]

    with result_path.open("r", encoding="utf-8-sig") as f:
        benchmark = json.load(f)

    tasks = load_tasks()
    scored = []
    scores = []

    for result in benchmark.get("results", []):
        task = tasks.get(result.get("category"))
        evaluation = (
            evaluate(task, result)
            if task else {
                "status": "task_definition_missing",
                "score": None,
                "details": ["No matching task definition."]
            }
        )

        if evaluation["score"] is not None:
            scores.append(evaluation["score"])

        scored.append({
            "task_id": result.get("task_id"),
            "category": result.get("category"),
            "title": task.get("title") if task else None,
            "evaluator": task.get("evaluator") if task else None,
            "evaluation": evaluation,
            "latency_seconds": result.get("latency_seconds"),
            "completion_tokens": result.get("completion_tokens")
        })

    report = {
        "source_file": str(result_path),
        "model": benchmark.get("model"),
        "task_count": len(scored),
        "automatically_scored": len(scores),
        "average_score": round(sum(scores) / len(scores), 2) if scores else None,
        "results": scored
    }

    output_path = RESULTS_DIR / f"score_{result_path.stem}.json"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"\nModel: {report['model']}")
    print(f"Tasks: {report['task_count']}")
    print(f"Automatically scored: {report['automatically_scored']}")
    print(f"Average score: {report['average_score']}")
    print("\nTask results:")

    for item in scored:
        evaluation = item["evaluation"]
        score = evaluation["score"]
        score_text = f"{score}/100" if score is not None else "N/A"
        print(f"  {item['task_id']:<24} {evaluation['status']:<12} {score_text}")

    print(f"\nReport saved: {output_path}")


if __name__ == "__main__":
    main()

