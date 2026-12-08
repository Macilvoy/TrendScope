import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent
INPUT_DIR = V2_DIR / "manual_benchmark" / "imported_runs"
OUTPUT_DIR = V2_DIR / "results" / "webchat_rescored_20261205"

sys.path.insert(0, str(HERE))
import score_results

NAMES = (
    "run_webchat_deepseek_20261205_000853.json",
    "run_webchat_qwen37_20261205_000853.json",
    "run_webchat_qwencoder_20261205_000853.json",
)

def main():
    prepared = []

    for name in NAMES:
        source = INPUT_DIR / name
        if not source.is_file():
            raise FileNotFoundError(source)

        raw = json.loads(source.read_text(encoding="utf-8-sig"))
        if raw.get("execution_type") != "web_chat":
            raise ValueError(f"{name}: unexpected execution_type")
        if raw.get("task_count") != 75 or len(raw.get("results", [])) != 75:
            raise ValueError(f"{name}: expected exactly 75 task results")
        if raw.get("repeat_count") != 1:
            raise ValueError(f"{name}: expected repeat_count=1")

        rebuilt, scored = score_results.process_benchmark(raw, source)
        prepared.append((source, rebuilt, scored))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for source, rebuilt, scored in prepared:
        output_name = "score_" + source.name
        output = OUTPUT_DIR / output_name
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite: {output}")

        rebuilt["rescore_provenance"] = {
            "source_report": str(source),
            "method": "imported raw web-chat responses; current task definitions",
            "original_reports_modified": False,
        }

        with output.open("x", encoding="utf-8") as f:
            json.dump(rebuilt, f, indent=2, ensure_ascii=False)
            f.write("\n")

        print(f"\n{rebuilt['model']}")
        print(f"  attempts: {rebuilt['attempt_count']}")
        print(f"  scored: {rebuilt['automatically_scored']}")
        print(f"  average: {rebuilt['average_score']}")
        print(f"  output: {output}")

    print("\nRESCORE COMPLETE.")

if __name__ == "__main__":
    main()
