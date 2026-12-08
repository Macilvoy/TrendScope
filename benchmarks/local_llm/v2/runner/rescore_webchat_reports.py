import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent
RESULTS_DIR = V2_DIR / "results"
OUTPUT_DIR = RESULTS_DIR / "webchat_rescored_20261204"

sys.path.insert(0, str(HERE))
import score_results

NAMES = (
    "score_run_webchat_claude_20261203_210345.json",
    "score_run_webchat_gemini_20261203_210345.json",
    "score_run_webchat_gpt_20261203_210345.json",
    "score_run_webchat_mistral_20261203_210345.json",
)

RAW_FIELDS = (
    "task_id", "category", "repeat", "status", "model",
    "finish_reason", "error", "reason", "response",
    "reasoning_content", "prompt_tokens", "completion_tokens",
    "total_tokens", "latency_seconds",
    "time_to_first_token_seconds", "generation_seconds",
    "generation_tokens_per_second", "cached_prompt_tokens",
    "latency_measurement", "generation_measurement",
    "metadata_recovery_status",
)

def reconstruct(report, source):
    results = []
    for item in report["results"]:
        rebuilt = {key: item.get(key) for key in RAW_FIELDS}
        if rebuilt.get("reasoning_content") is None:
            rebuilt.pop("reasoning_content")
        results.append(rebuilt)
    counts = Counter(item["status"] for item in results)

    raw = {
        "benchmark_version": report["benchmark_version"],
        "model": report["model"],
        "base_url": report["base_url"],
        "execution_type": report.get("execution_type"),
        "agent": report.get("agent"),
        "reasoning_effort": report.get("reasoning_effort"),
        "agent_version": report.get("agent_version"),
        "selected_task_ids": report.get("selected_task_ids", []),
        "duration_seconds": report.get("duration_seconds"),
        "repeat_count": report["repeat_count"],
        "task_count": report["task_count"],
        "total_attempts": len(results),
        "success_count": counts["success"],
        "incomplete_count": counts["incomplete"],
        "error_count": counts["error"],
        "skipped_count": counts["skipped"],
        "results": results,
        "runtime_metadata": report.get("runtime_metadata"),
        "process_memory": report.get("process_memory"),
        "runtime_metrics_before": report.get("runtime_metrics_before"),
        "runtime_metrics_after": report.get("runtime_metrics_after"),
        "runtime_metrics_delta": report.get("runtime_metrics_delta"),
        "runtime_metrics_derived": report.get("runtime_metrics_derived"),
        "benchmark_request": report.get("benchmark_request"),
    }

    if raw["execution_type"] != "web_chat":
        raise ValueError(f"{source.name}: unexpected execution_type")
    if len(results) != 75:
        raise ValueError(f"{source.name}: expected 75 results, got {len(results)}")
    if raw["task_count"] != 75 or raw["repeat_count"] != 1:
        raise ValueError(f"{source.name}: unexpected task/repeat metadata")

    return raw

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True) if args.write else None

    for name in NAMES:
        source = RESULTS_DIR / name
        if not source.is_file():
            raise FileNotFoundError(source)

        report = json.loads(source.read_text(encoding="utf-8-sig"))
        raw = reconstruct(report, source)
        rebuilt, scored = score_results.process_benchmark(raw, source)

        output = OUTPUT_DIR / name
        if args.write:
            if output.exists():
                raise FileExistsError(f"Refusing to overwrite: {output}")
            rebuilt["rescore_provenance"] = {
                "source_report": str(source),
                "method": "reconstructed raw results; current task definitions",
                "original_reports_modified": False,
            }
            with output.open("x", encoding="utf-8") as f:
                json.dump(rebuilt, f, indent=2, ensure_ascii=False)
                f.write("\n")

        ts = {
            item["task_id"]: item["evaluation"]
            for item in scored
            if item["task_id"] in {"TS-004", "TS-006"}
        }
        print(f"\n{report['model']}")
        print(f"  attempts: {rebuilt['attempt_count']}")
        print(f"  scored: {rebuilt['automatically_scored']}")
        print(f"  average: {rebuilt['average_score']}")
        for task_id in ("TS-004", "TS-006"):
            evaluation = ts.get(task_id)
            if evaluation is None:
                print(f"  {task_id}: missing")
            else:
                print(
                    f"  {task_id}: {evaluation['status']} "
                    f"({evaluation['score']}) ? "
                    f"{'; '.join(evaluation.get('details', []))}"
                )
        print(f"  output: {output if args.write else 'DRY RUN ? not written'}")

    print("\nRESCORE DRY RUN PASSED." if not args.write else "\nRESCORE COMPLETE.")

if __name__ == "__main__":
    main()
