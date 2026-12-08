import copy
import json
import re
import sys
from pathlib import Path

import score_results as scorer

RESULTS_DIR = scorer.RESULTS_DIR
OUTPUT_DIR = RESULTS_DIR / "historical_provisional"

LEGACY_PREFIXES = {
    "agent": "AGENT",
    "coding": "CODE",
    "frontier": "FRONTIER",
    "memory": "MEM",
    "reasoning": "REASON",
    "structured_output": "JSON",
    "trendscope": "TS",
}

LEGACY_PATTERN = re.compile(
    r"^(agent|coding|frontier|memory|reasoning|structured_output|trendscope)_(\d{3})$"
)


def normalize_id(task_id, category=None):
    if not isinstance(task_id, str):
        return task_id

    match = LEGACY_PATTERN.fullmatch(task_id)
    if not match:
        return task_id

    legacy_category, number = match.groups()

    if category is not None and category != legacy_category:
        return task_id

    return f"{LEGACY_PREFIXES[legacy_category]}-{number}"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    run_files = sorted(
        path for path in RESULTS_DIR.glob("run_*.json")
        if not path.name.endswith("_metadata_backfill.json")
    )

    print(f"Independent raw runs found: {len(run_files)}")

    if "--dry-run" in sys.argv:
        legacy = current = unknown = existing = 0
        for path in run_files:
            if (OUTPUT_DIR / f"score_provisional_{path.stem}.json").exists():
                existing += 1
            with path.open("r", encoding="utf-8-sig") as handle:
                data = json.load(handle)
            ids = [item.get("task_id") for item in data.get("results", [])]
            if any(LEGACY_PATTERN.fullmatch(value or "") for value in ids):
                legacy += 1
            elif all(
                isinstance(value, str)
                and re.fullmatch(r"(AGENT|CODE|FRONTIER|MEM|REASON|JSON|TS)-\d{3}", value)
                for value in ids
            ):
                current += 1
            else:
                unknown += 1
            print(f"DRY-RUN: {path.name} | {len(ids)} results")
        print(f"Legacy-ID runs: {legacy}")
        print(f"Current-ID runs: {current}")
        print(f"Unknown-ID runs: {unknown}")
        print(f"Existing provisional outputs: {existing}")
        print("No scoring performed; no reports written.")
        return

    print(f"Output directory: {OUTPUT_DIR}")
    print()

    processed = 0
    failed = 0
    skipped = 0

    for source_path in run_files:
        output_path = OUTPUT_DIR / f"score_provisional_{source_path.stem}.json"

        if output_path.exists():
            print(f"SKIPPED (output exists): {source_path.name}")
            skipped += 1
            continue

        try:
            with source_path.open("r", encoding="utf-8-sig") as handle:
                original = json.load(handle)

            normalized = copy.deepcopy(original)
            mapped_ids = []

            for result in normalized.get("results", []):
                old_id = result.get("task_id")
                new_id = normalize_id(old_id, result.get("category"))
                if new_id != old_id:
                    mapped_ids.append({"from": old_id, "to": new_id})
                    result["task_id"] = new_id

            if isinstance(normalized.get("selected_task_ids"), list):
                normalized_selected = []
                for old_id in normalized["selected_task_ids"]:
                    new_id = normalize_id(old_id)
                    if new_id != old_id:
                        mapped_ids.append({"from": old_id, "to": new_id})
                    normalized_selected.append(new_id)
                normalized["selected_task_ids"] = normalized_selected

            report, scored = scorer.process_benchmark(
                normalized,
                source_path
            )

            # Restore original IDs in the scored entries.
            original_results = original.get("results", [])
            if len(original_results) != len(scored):
                raise ValueError("Scored result count differs from raw result count.")

            for raw_result, scored_item in zip(original_results, scored):
                scored_item["task_id"] = raw_result.get("task_id")

            report["task_count"] = original.get("task_count", report["task_count"])
            report["selected_task_ids"] = original.get("selected_task_ids", [])
            report["rescore_provenance"] = {
                "classification": "provisional_current_definitions",
                "scoring_task_definition_version": scorer.BENCHMARK_VERSION,
                "historical_task_equivalence_verified": False,
                "legacy_ids_normalized": mapped_ids,
                "raw_source_unchanged": True,
                "metadata_backfill_duplicates_excluded": True,
            }

            report["results"] = scored

            # Exclusive creation prevents accidental overwrites.
            with output_path.open("x", encoding="utf-8") as handle:
                json.dump(report, handle, indent=2, ensure_ascii=False)

            print(
                f"OK: {source_path.name} | "
                f"{report['average_score']} | "
                f"{report['automatically_scored']}/{report['attempt_count']} scored"
            )
            processed += 1

        except Exception as exc:
            print(f"FAILED: {source_path.name} | {type(exc).__name__}: {exc}")
            failed += 1

    print()
    print(f"Processed: {processed}")
    print(f"Failed:    {failed}")
    print(f"Skipped:   {skipped}")
    print(f"Reports:   {OUTPUT_DIR}")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()


