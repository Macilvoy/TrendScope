import argparse
import ast
import json
import math
import re
import subprocess
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path
from typing import Any, List

try:
    from validate_results import (
        load_tasks as load_validation_tasks,
        validate_run,
    )
except ImportError:
    from runner.validate_results import (
        load_tasks as load_validation_tasks,
        validate_run,
    )

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
BENCHMARK_VERSION = "2.1"


def load_tasks():
    tasks = {}
    for path in sorted(TASKS_DIR.glob("*.jsonl")):
        with path.open("r", encoding="utf-8-sig") as f:
            for line_number, line in enumerate(f, 1):
                if not line.strip():
                    continue
                task = json.loads(line)
                task.setdefault("category", path.stem)
                task.setdefault("task_id", task.get("id") or f"{path.stem}_{line_number:03d}")
                task_id = task["task_id"]
                if task_id in tasks:
                    raise ValueError(f"Duplicate task ID: {task_id}")
                tasks[task_id] = task
    return tasks


def exact_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return (
            actual.keys() == expected.keys()
            and all(exact_equal(actual[k], expected[k]) for k in expected)
        )
    if isinstance(expected, list):
        return (
            len(actual) == len(expected)
            and all(exact_equal(a, b) for a, b in zip(actual, expected))
        )
    return actual == expected


def numeric_equal(actual, expected):
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(actual) is type(expected) and actual == expected

    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return math.isfinite(actual) and math.isfinite(expected) and actual == expected

    if type(actual) is not type(expected):
        return False

    if isinstance(expected, dict):
        return (
            actual.keys() == expected.keys()
            and all(numeric_equal(actual[k], expected[k]) for k in expected)
        )

    if isinstance(expected, list):
        return (
            len(actual) == len(expected)
            and all(numeric_equal(a, b) for a, b in zip(actual, expected))
        )

    return actual == expected


def strip_thinking_blocks(response):
    text = str(response or "")
    return re.sub(
        r"<think\b[^>]*>.*?</think\s*>",
        "",
        text,
        flags=re.IGNORECASE | re.DOTALL
    ).strip()


def extract_json_payload(response):
    text = strip_thinking_blocks(response).strip()

    # Allow one complete JSON code fence, but no surrounding prose.
    fence = re.fullmatch(
        r"```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```",
        text,
        flags=re.IGNORECASE
    )
    if fence:
        return fence.group(1).strip()

    # Otherwise the entire response must be the JSON value.
    return text


def check_json(response, task):
    text = extract_json_payload(response)

    try:
        actual = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        return False, f"Invalid JSON: {exc}"

    expected = task["expected"]
    if exact_equal(actual, expected):
        return True, "JSON matches expected value and exact types."

    if isinstance(actual, dict) and isinstance(expected, dict):
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        if missing or extra:
            return False, f"JSON key mismatch; missing={missing}, extra={extra}"

    return False, "JSON differs from expected value or contains incorrect types."

def check_json_numeric_equivalent(response, task):
    text = extract_json_payload(response)

    try:
        actual = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        return False, f"Invalid JSON: {exc}"

    expected = task["expected"]
    if numeric_equal(actual, expected):
        return True, "JSON matches expected structure and values; integer/float representations are equivalent."

    if isinstance(actual, dict) and isinstance(expected, dict):
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        if missing or extra:
            return False, f"JSON key mismatch; missing={missing}, extra={extra}"

    return False, "JSON differs from expected values or contains incorrect types."


def check_numeric(response, task):
    text = strip_thinking_blocks(response)
    pattern = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"

    if not re.fullmatch(pattern, text):
        return False, "Expected exactly one numeric answer without additional text."

    try:
        actual = float(text)
        expected = float(task["expected"])
        tolerance = float(task.get("tolerance", 0))
    except (ValueError, TypeError):
        return False, "Could not parse numeric answer."

    if not math.isfinite(actual):
        return False, "Answer is not finite."

    passed = abs(actual - expected) <= tolerance
    return passed, (
        f"Answer: {actual}; expected: {expected}; "
        f"tolerance: {tolerance}."
    )




def run_isolated_code_test(
    source, function_name, call_args, expected,
    require_new_list=False, preserve_arguments=False
):
    worker_code = r"""
import ast
import json
import os
import sys
from collections import Counter
from itertools import groupby
from typing import Any, List

if os.name != "nt":
    import resource
    memory_limit = 512 * 1024 * 1024
    resource.setrlimit(
        resource.RLIMIT_AS, (memory_limit, memory_limit)
    )
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))

payload = json.load(sys.stdin)
tree = ast.parse(payload["source"])
fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef))

safe_builtins = {
    "type": type, "isinstance": isinstance, "int": int,
    "bool": bool, "float": float, "str": str, "len": len,
    "range": range, "enumerate": enumerate, "zip": zip,
    "list": list, "tuple": tuple, "set": set, "dict": dict,
    "sum": sum, "min": min, "max": max, "sorted": sorted,
    "reversed": reversed, "abs": abs, "all": all, "any": any,
    "round": round, "map": map, "filter": filter,
    "iter": iter, "next": next, "StopIteration": StopIteration
}
namespace = {
    "__builtins__": safe_builtins,
    "Counter": Counter,
    "groupby": groupby,
    "List": List,
    "Any": Any,
}
module = ast.Module(body=[fn], type_ignores=[])
ast.fix_missing_locations(module)
exec(compile(module, "<benchmark-code>", "exec"), namespace, namespace)
def exact_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return (
            actual.keys() == expected.keys()
            and all(exact_equal(actual[k], expected[k]) for k in expected)
        )
    if isinstance(expected, list):
        return (
            len(actual) == len(expected)
            and all(exact_equal(a, b) for a, b in zip(actual, expected))
        )
    return actual == expected

call_args = payload["args"]
original_args = json.loads(json.dumps(call_args))
result = namespace[payload["function_name"]](*call_args)

correct = exact_equal(result, payload["expected"])

if payload["require_new_list"]:
    correct = (
        correct
        and type(result) is list
        and not any(result is arg for arg in call_args)
    )

if payload["preserve_arguments"]:
    correct = correct and exact_equal(call_args, original_args)

print(json.dumps({"correct": bool(correct)}))
"""

    payload = json.dumps({
        "source": source,
        "function_name": function_name,
        "args": call_args,
        "expected": expected,
        "require_new_list": require_new_list,
        "preserve_arguments": preserve_arguments,
    })

    worker_python = (
        sys._base_executable
        if sys.platform == "win32"
        else sys.executable
    )

    process = subprocess.Popen(
        [worker_python, "-c", worker_code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    job = None
    process_handle = None
    kernel = None

    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class BasicLimitInformation(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class IoCounters(ctypes.Structure):
                _fields_ = [
                    ("ReadOperationCount", ctypes.c_ulonglong),
                    ("WriteOperationCount", ctypes.c_ulonglong),
                    ("OtherOperationCount", ctypes.c_ulonglong),
                    ("ReadTransferCount", ctypes.c_ulonglong),
                    ("WriteTransferCount", ctypes.c_ulonglong),
                    ("OtherTransferCount", ctypes.c_ulonglong),
                ]

            class ExtendedLimitInformation(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", BasicLimitInformation),
                    ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)

            kernel.CreateJobObjectW.argtypes = [
                ctypes.c_void_p, wintypes.LPCWSTR
            ]
            kernel.CreateJobObjectW.restype = wintypes.HANDLE

            kernel.SetInformationJobObject.argtypes = [
                wintypes.HANDLE, ctypes.c_int,
                ctypes.c_void_p, wintypes.DWORD
            ]
            kernel.SetInformationJobObject.restype = wintypes.BOOL

            kernel.OpenProcess.argtypes = [
                wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
            ]
            kernel.OpenProcess.restype = wintypes.HANDLE

            kernel.AssignProcessToJobObject.argtypes = [
                wintypes.HANDLE, wintypes.HANDLE
            ]
            kernel.AssignProcessToJobObject.restype = wintypes.BOOL

            kernel.TerminateJobObject.argtypes = [
                wintypes.HANDLE, wintypes.UINT
            ]
            kernel.TerminateJobObject.restype = wintypes.BOOL

            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel.CloseHandle.restype = wintypes.BOOL

            job = kernel.CreateJobObjectW(None, None)
            if not job:
                raise OSError(
                    ctypes.get_last_error(), "CreateJobObjectW failed"
                )

            limits = ExtendedLimitInformation()
            limits.BasicLimitInformation.LimitFlags = 0x100 | 0x2000
            limits.ProcessMemoryLimit = 512 * 1024 * 1024

            if not kernel.SetInformationJobObject(
                job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
            ):
                raise OSError(
                    ctypes.get_last_error(),
                    "SetInformationJobObject failed"
                )

            process_handle = kernel.OpenProcess(
                0x0100 | 0x0001, False, process.pid
            )
            if not process_handle:
                raise OSError(
                    ctypes.get_last_error(), "OpenProcess failed"
                )

            if not kernel.AssignProcessToJobObject(job, process_handle):
                raise OSError(
                    ctypes.get_last_error(),
                    "AssignProcessToJobObject failed"
                )

        try:
            stdout, stderr = process.communicate(
                input=payload, timeout=3
            )
        except subprocess.TimeoutExpired:
            if job and kernel:
                kernel.TerminateJobObject(job, 1)
            else:
                process.kill()
            process.communicate()
            raise TimeoutError(
                "Generated code exceeded the 3-second limit."
            )

        if process.returncode != 0:
            raise RuntimeError(
                "Isolated worker exited with code "
                f"{process.returncode}: {stderr[-500:]}"
            )

        return json.loads(stdout)["correct"]

    finally:
        if process.poll() is None:
            if job and kernel:
                kernel.TerminateJobObject(job, 1)
            process.kill()
            process.wait()

        if process_handle and kernel:
            kernel.CloseHandle(process_handle)
        if job and kernel:
            kernel.CloseHandle(job)


def check_code(response, task=None):
    default_config = {
        "function_name": "even_numbers",
        "parameters": ["values"],
        "tests": [
            {
                "name": "mixed integers and order",
                "args": [[0, 1, 2, -3, -4, 5]],
                "expected": [0, 2, -4],
                "require_new_list": True,
                "preserve_arguments": True
            },
            {
                "name": "negative even integers",
                "args": [[-8, -5, -2, 1]],
                "expected": [-8, -2],
                "require_new_list": True,
                "preserve_arguments": True
            },
            {
                "name": "excludes floats",
                "args": [[2.0, 4.0, 3.0, 0, -2.0]],
                "expected": [0],
                "require_new_list": True,
                "preserve_arguments": True
            },
            {
                "name": "excludes booleans",
                "args": [[True, False, 2, 4]],
                "expected": [2, 4],
                "require_new_list": True,
                "preserve_arguments": True
            },
            {
                "name": "empty input",
                "args": [[]],
                "expected": [],
                "require_new_list": True,
                "preserve_arguments": True
            },
            {
                "name": "new list and no input mutation",
                "args": [[2, 3, 4]],
                "expected": [2, 4],
                "require_new_list": True,
                "preserve_arguments": True
            }
        ]
    }

    config = (
        task.get("code", default_config)
        if task is not None
        else default_config
    )

    function_name = config.get("function_name")
    parameters = config.get("parameters")
    tests = config.get("tests")

    if (
        not isinstance(function_name, str)
        or not function_name.isidentifier()
        or not isinstance(parameters, list)
        or not all(
            isinstance(name, str) and name.isidentifier()
            for name in parameters
        )
        or len(parameters) != len(set(parameters))
        or not isinstance(tests, list)
        or not tests
    ):
        return 0, ["Invalid code evaluator configuration."]

    text = strip_thinking_blocks(response)
    fenced = re.findall(
        r"```([A-Za-z0-9_+-]*)\s*([\s\S]*?)```",
        text
    )

    python_fences = [
        code.strip() for language, code in fenced
        if language.strip().lower() in ("python", "py")
    ]
    if python_fences:
        source = python_fences[-1]
    elif fenced:
        source = fenced[-1][1].strip()
    else:
        source = text

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return 0, [f"Invalid Python syntax: {exc}"]

    allowed_imports = {
        "collections": {"Counter"},
        "itertools": {"groupby"},
        "typing": {"List", "Any"},
    }
    functions = []

    for statement in tree.body:
        if isinstance(statement, ast.FunctionDef):
            functions.append(statement)
            continue

        if isinstance(statement, ast.ImportFrom):
            permitted_names = allowed_imports.get(statement.module)
            if (
                statement.level != 0
                or permitted_names is None
                or not statement.names
                or any(
                    alias.name not in permitted_names or alias.asname is not None
                    for alias in statement.names
                )
            ):
                return 0, ["Unsupported import statement."]
            continue

        return 0, ["Only approved imports and one function definition are permitted."]

    if len(functions) != 1:
        return 0, ["Expected exactly one function definition."]

    fn = functions[0]
    if fn.name != function_name:
        return 0, [f"Function must be named {function_name}."]

    args = fn.args
    actual_parameters = [arg.arg for arg in args.args]

    if (
        actual_parameters != parameters
        or args.posonlyargs
        or args.kwonlyargs
        or args.vararg
        or args.kwarg
        or args.defaults
        or args.kw_defaults
    ):
        return 0, [
            f"Function must accept exactly these parameters: {parameters}."
        ]

    allowed_nodes = (
        ast.Module, ast.FunctionDef, ast.arguments, ast.arg,
        ast.Return, ast.Assign, ast.AugAssign, ast.Expr, ast.Pass, ast.Delete, ast.Del,
    ast.Try, ast.ExceptHandler,
        ast.For, ast.While, ast.If, ast.Break, ast.Continue,
        ast.List, ast.Tuple, ast.Set, ast.Dict,
        ast.ListComp, ast.SetComp, ast.DictComp,
        ast.GeneratorExp, ast.comprehension,
        ast.Name, ast.Load, ast.Store, ast.Constant,
        ast.Subscript, ast.Slice,
        ast.BinOp, ast.Mod, ast.Add, ast.Sub, ast.Mult,
        ast.Div, ast.FloorDiv, ast.Pow,
        ast.Compare, ast.Eq, ast.NotEq, ast.Is, ast.IsNot,
        ast.In, ast.NotIn, ast.Lt, ast.Gt, ast.LtE, ast.GtE,
        ast.BoolOp, ast.And, ast.Or,
        ast.UnaryOp, ast.Not, ast.USub, ast.UAdd,
        ast.IfExp,
        ast.Call, ast.Starred, ast.Attribute, ast.Lambda, ast.keyword
    )

    if any(not isinstance(node, allowed_nodes) for node in ast.walk(fn)):
        return 0, ["Unsupported Python syntax."]

    allowed_methods = {
        "append", "extend", "insert",
        "add", "discard", "remove",
        "pop", "clear", "copy",
        "count", "index", "sort", "reverse",
        "get", "keys", "values", "items", "update", "setdefault"
    }

    parents = {
        child: parent
        for parent in ast.walk(fn)
        for child in ast.iter_child_nodes(parent)
    }

    for node in ast.walk(fn):
        if isinstance(node, ast.Starred):
            parent = parents.get(node)
            if (
                not isinstance(parent, ast.Call)
                or not isinstance(parent.func, ast.Name)
                or parent.func.id != "zip"
                or node not in parent.args
            ):
                return 0, ["Starred unpacking is only permitted in zip(...)."]

        if isinstance(node, ast.Lambda):
            args = node.args
            parent = parents.get(node)
            call = parents.get(parent) if parent is not None else None

            if (
                len(args.args) != 1
                or args.posonlyargs
                or args.kwonlyargs
                or args.vararg
                or args.kwarg
                or args.defaults
                or args.kw_defaults
                or not isinstance(parent, ast.keyword)
                or parent.arg != "key"
                or not isinstance(call, ast.Call)
                or not (
                    (
                        isinstance(call.func, ast.Name)
                        and call.func.id in {"sorted", "groupby"}
                        and len(call.args) == 1
                    )
                    or (
                        isinstance(call.func, ast.Attribute)
                        and call.func.attr == "sort"
                        and len(call.args) == 0
                    )
                )
            ):
                return 0, ["Lambdas are only permitted as sorted/groupby(key=...) or list.sort(key=...)."]

        if isinstance(node, ast.Attribute):
            parent = parents.get(node)
            if (
                node.attr not in allowed_methods
                or not isinstance(parent, ast.Call)
                or parent.func is not node
            ):
                return 0, ["Only approved collection methods may be called."]

        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in {
                    "type", "isinstance", "int", "bool", "float", "str",
                    "len", "range", "enumerate", "zip",
                    "list", "tuple", "set", "dict",
                    "sum", "min", "max", "sorted", "reversed",
                    "abs", "all", "any", "round",
                    "map", "filter", "Counter", "groupby", "iter", "next"
                }:
                    return 0, ["Unsupported function call."]
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr not in allowed_methods:
                    return 0, ["Unsupported method call."]
            else:
                return 0, ["Unsupported function call."]

            if node.keywords:
                valid_sorted = (
                    isinstance(node.func, ast.Name)
                    and node.func.id in {"sorted", "groupby"}
                    and len(node.args) == 1
                )
                valid_method_sort = (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "sort"
                    and len(node.args) == 0
                )
                if (
                    not (valid_sorted or valid_method_sort)
                    or len(node.keywords) != 1
                    or node.keywords[0].arg != "key"
                    or not isinstance(node.keywords[0].value, ast.Lambda)
                ):
                    return 0, ["Only sorted(..., key=lambda ...), groupby(..., key=lambda ...), and list.sort(key=lambda ...) are permitted."]

    safe_builtins = {
        "type": type,
        "isinstance": isinstance,
        "int": int,
        "bool": bool,
        "float": float,
        "str": str,
        "len": len,
        "range": range,
        "enumerate": enumerate,
        "zip": zip,
        "list": list,
        "tuple": tuple,
        "set": set,
        "dict": dict,
        "sum": sum,
        "min": min,
        "max": max,
        "sorted": sorted,
        "reversed": reversed,
        "abs": abs,
        "all": all,
        "any": any,
        "round": round,
        "map": map,
        "filter": filter,
        "iter": iter,
        "next": next,
        "StopIteration": StopIteration
    }

    namespace = {
        "__builtins__": safe_builtins,
        "Counter": Counter,
        "groupby": groupby,
        "List": List,
        "Any": Any,
    }
    try:
        function_tree = ast.Module(body=[fn], type_ignores=[])
        ast.fix_missing_locations(function_tree)
        exec(
            compile(function_tree, "<benchmark-code>", "exec"),
            namespace,
            namespace
        )
        function = namespace[function_name]
    except Exception as exc:
        return 0, [f"Could not load function: {type(exc).__name__}: {exc}"]

    details = []
    passed = 0

    for index, test in enumerate(tests, 1):
        if (
            not isinstance(test, dict)
            or not isinstance(test.get("args"), list)
            or len(test["args"]) != len(parameters)
            or "expected" not in test
        ):
            return 0, [f"Invalid test configuration at index {index}."]

        label = test.get("name", f"test {index}")

        try:
            call_args = json.loads(json.dumps(test["args"]))

            correct = run_isolated_code_test(
                source,
                function_name,
                call_args,
                test["expected"],
                require_new_list=bool(test.get("require_new_list")),
                preserve_arguments=bool(test.get("preserve_arguments")),
            )

        except Exception as exc:
            details.append(
                f"{label}: FAIL ({type(exc).__name__}: {exc})"
            )
            continue

        passed += int(correct)
        details.append(f"{label}: {'PASS' if correct else 'FAIL'}")

    return round(100 * passed / len(tests)), details




def check_agent010_tool_plan(response, task):
    text = extract_json_payload(response)
    try:
        actual = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        return False, f"Invalid JSON: {exc}"
    if not isinstance(actual, dict):
        return False, "Expected a JSON object."
    calls = actual.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 2:
        return False, "Expected exactly two tool calls."
    if not isinstance(calls[0], dict):
        return False, "First tool call must be an object."
    if calls[0].get("repeat_until") == "$list_tasks_page.next_cursor == null":
        calls[0]["repeat_until"] = "$result.next_cursor == null"
    if exact_equal(actual, task["expected"]):
        return True, "Pagination plan matches the expected structure."
    return False, "Tool-call plan does not match the required pagination and summary sequence."
def check_mem007_requirements_preferences(response, task):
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
    if not isinstance(actual["preferred_theme"], str) or actual["preferred_theme"] not in accepted_themes:
        return False, "Preferred theme does not express the requested dark dashboard theme."

    return True, "Requirements and technologies match; equivalent theme wording accepted."


def evaluate(task, result):
    if result.get("status") == "skipped":
        return {
            "status": "skipped",
            "score": None,
            "details": [
                result.get("reason", "Task was not attempted.")
            ]
        }

    if (
        result.get("finish_reason") == "length"
        or result.get("status") == "incomplete"
    ):
        return {
            "status": "incomplete",
            "score": None,
            "details": ["Generation reached its token limit."]
        }

    if result.get("status") != "success":
        return {
            "status": "request_failed",
            "score": None,
            "details": ["Benchmark request failed."]
        }

    response = result.get("response") or ""
    if "<channel|>" in response:
        response = response.rsplit("<channel|>", 1)[1].strip()

    evaluator = task.get("evaluator")

    if evaluator == "mem007_requirements_preferences":
        passed, detail = check_mem007_requirements_preferences(response, task)
        score = 100 if passed else 0
        details = [detail]
    elif evaluator == "agent010_tool_plan":
        passed, detail = check_agent010_tool_plan(response, task)
        score = 100 if passed else 0
        details = [detail]
    elif evaluator == "json_exact":
        passed, detail = check_json(response, task)
        score = 100 if passed else 0
        details = [detail]
    elif evaluator == "json_numeric_equivalent":
        passed, detail = check_json_numeric_equivalent(response, task)
        score = 100 if passed else 0
        details = [detail]

    elif evaluator == "numeric_answer":
        passed, detail = check_numeric(response, task)
        score = 100 if passed else 0
        details = [detail]

    elif evaluator == "code_static":
        score, details = check_code(response, task)

    else:
        return {
            "status": "unsupported_evaluator",
            "score": None,
            "details": [f"Unknown evaluator: {evaluator}"]
        }

    score = round(score * task.get("max_score", 100) / 100)
    status = "passed" if score == 100 else "partial" if score > 0 else "failed"

    return {"status": status, "score": score, "details": details}



def build_report(benchmark, result_path, tasks, scored):
    scores = [
        item["evaluation"]["score"]
        for item in scored
        if item["evaluation"]["score"] is not None
    ]

    scored_task_ids = {
        item.get("task_id") or item.get("category")
        for item in scored
        if item["evaluation"]["score"] is not None
    }

    statuses = [
        item["evaluation"].get(
            "status",
            (
                "unscored"
                if item["evaluation"].get("score") is None
                else "passed"
                if item["evaluation"]["score"] > 0
                else "failed"
            )
        )
        for item in scored
    ]

    attempt_count = len(scored)
    completed_count = sum(
        status in ("passed", "partial", "failed")
        for status in statuses
    )
    incomplete_count = statuses.count("incomplete")
    request_failed_count = statuses.count("request_failed")
    skipped_count = statuses.count("skipped")
    unsupported_evaluator_count = statuses.count("unsupported_evaluator")
    task_definition_missing_count = statuses.count("task_definition_missing")

    return {
        "benchmark_version": BENCHMARK_VERSION,
        "source_file": str(result_path),
        "model": benchmark.get("model"),
        "execution_type": benchmark.get("execution_type"),
        "agent": benchmark.get("agent"),
        "reasoning_effort": benchmark.get("reasoning_effort"),
        "agent_version": benchmark.get("agent_version"),
        "selected_task_ids": benchmark.get("selected_task_ids", []),
        "duration_seconds": benchmark.get("duration_seconds"),
        "base_url": benchmark.get("base_url"),
        "runtime_metadata": benchmark.get("runtime_metadata"),
        "process_memory": benchmark.get("process_memory"),
        "runtime_metrics_before": benchmark.get("runtime_metrics_before"),
        "runtime_metrics_after": benchmark.get("runtime_metrics_after"),
        "runtime_metrics_delta": benchmark.get("runtime_metrics_delta"),
        "runtime_metrics_derived": benchmark.get("runtime_metrics_derived"),
        "benchmark_request": benchmark.get("benchmark_request"),
        "task_count": len(tasks),
        "unique_tasks_scored": len(scored_task_ids),
        "repeat_count": benchmark.get("repeat_count", 1),
        "attempt_count": attempt_count,
        "automatically_scored": len(scores),
        "average_score": round(sum(scores) / len(scores), 2) if scores else None,
        "response_completion_rate_percent": (
            round(100 * completed_count / attempt_count, 2)
            if attempt_count else None
        ),
        "scoring_coverage_percent": (
            round(100 * len(scores) / attempt_count, 2)
            if attempt_count else None
        ),
        "incomplete_count": incomplete_count,
        "request_failed_count": request_failed_count,
        "skipped_count": skipped_count,
        "unsupported_evaluator_count": unsupported_evaluator_count,
        "task_definition_missing_count": task_definition_missing_count,
        "aggregation": "unweighted_arithmetic_mean_across_scored_attempts",
        "results": scored
    }





def normalize_legacy_task_id(task_id, known_tasks):
    prefixes = {
        "agent": "AGENT",
        "coding": "CODE",
        "frontier": "FRONTIER",
        "memory": "MEM",
        "reasoning": "REASON",
        "structured_output": "JSON",
        "trendscope": "TS",
    }
    if not isinstance(task_id, str):
        return task_id
    prefix, separator, number = task_id.rpartition("_")
    if separator and prefix in prefixes and len(number) == 3 and number.isdigit():
        candidate = f"{prefixes[prefix]}-{number}"
        if candidate in known_tasks:
            return candidate
    return task_id

def process_benchmark(benchmark, result_path):
    tasks = load_tasks()
    known_tasks = set(tasks)

    for result in benchmark.get("results", []):
        result["task_id"] = normalize_legacy_task_id(
            result.get("task_id"), known_tasks
        )

    selected_ids = benchmark.get("selected_task_ids")
    if isinstance(selected_ids, list):
        benchmark["selected_task_ids"] = [
            normalize_legacy_task_id(task_id, known_tasks)
            for task_id in selected_ids
        ]

    validation_tasks = load_validation_tasks()

    if benchmark.get("execution_type") == "hosted_agent":
        selected_ids = benchmark.get("selected_task_ids")

        if (
            not isinstance(selected_ids, list)
            or not selected_ids
            or any(not isinstance(task_id, str) or not task_id for task_id in selected_ids)
        ):
            raise ValueError(
                "Hosted-agent run requires a non-empty selected_task_ids list."
            )

        if len(selected_ids) != len(set(selected_ids)):
            raise ValueError("Hosted-agent run contains duplicate selected task IDs.")

        selected_id_set = set(selected_ids)
        validation_tasks = [
            task for task in validation_tasks
            if task.get("task_id") in selected_id_set
        ]

        if len(validation_tasks) != len(selected_ids):
            raise ValueError(
                "Hosted-agent run contains unknown selected task IDs."
            )

    validation_errors = validate_run(
        benchmark,
        validation_tasks
    )

    if validation_errors:
        raise ValueError("\n".join(validation_errors))

    tasks = load_tasks()
    scored = []

    for result in benchmark.get("results", []):
        task = tasks.get(result.get("task_id"))

        if task:
            evaluation = evaluate(task, result)
        else:
            evaluation = {
                "status": "task_definition_missing",
                "score": None,
                "details": ["No matching v2 task definition."]
            }

        scored.append({
            # Task definition
            "task_id": result.get("task_id"),
            "category": result.get("category"),
            "title": task.get("title") if task else None,
            "prompt": task.get("prompt") if task else None,
            "evaluator": task.get("evaluator") if task else None,
            "expected": task.get("expected") if task else None,
            "rubric": task.get("rubric") if task else None,
            "max_score": task.get("max_score") if task else None,

            # Execution
            "repeat": result.get("repeat"),
            "status": result.get("status"),
            "model": result.get("model"),
            "finish_reason": result.get("finish_reason"),
            "error": result.get("error"),
            "reason": result.get("reason"),

            # Model output
            "response": result.get("response"),
            "reasoning_content": result.get("reasoning_content"),

            # Performance
            "prompt_tokens": result.get("prompt_tokens"),
            "completion_tokens": result.get("completion_tokens"),
            "total_tokens": result.get("total_tokens"),
            "latency_seconds": result.get("latency_seconds"),
            "time_to_first_token_seconds": result.get(
                "time_to_first_token_seconds"
            ),
            "generation_seconds": result.get("generation_seconds"),
            "generation_tokens_per_second": result.get(
                "generation_tokens_per_second"
            ),
            "cached_prompt_tokens": result.get("cached_prompt_tokens"),
            "latency_measurement": result.get("latency_measurement"),
            "generation_measurement": result.get("generation_measurement"),
            "metadata_recovery_status": result.get(
                "metadata_recovery_status"
            ),

            # Deterministic evaluation
            "evaluation": evaluation
        })

    report = build_report(
        benchmark,
        result_path,
        tasks,
        scored
    )

    return report, scored


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("result_file", nargs="?")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    if args.result_file:
        result_path = Path(args.result_file)
    else:
        files = sorted(
            RESULTS_DIR.glob("run_*.json"),
            key=lambda p: p.stat().st_mtime
        )
        if not files:
            raise SystemExit("No v2 benchmark result files found.")
        result_path = files[-1]

    with result_path.open("r", encoding="utf-8-sig") as f:
        benchmark = json.load(f)

    try:
        report, scored = process_benchmark(benchmark, result_path)
    except ValueError as exc:
        print("VALIDATION FAILED:")
        for error in str(exc).splitlines():
            print(f" - {error}")
        raise SystemExit(1)

    print("Raw benchmark validation passed.")

    output_path = RESULTS_DIR / f"score_{result_path.stem}.json"
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"Benchmark version: {BENCHMARK_VERSION}")
    print(f"Model: {report['model']}")
    print(f"Tasks: {report['task_count']}")
    print(f"Automatically scored: {report['automatically_scored']}")
    print(f"Average score: {report['average_score']}")

    for item in scored:
        evaluation = item["evaluation"]
        print(
            f"  {item['category']:20} "
            f"{evaluation['status']:24} "
            f"{evaluation['score']}/100"
        )

    print(f"Report saved: {output_path}")


if __name__ == "__main__":
    main()


