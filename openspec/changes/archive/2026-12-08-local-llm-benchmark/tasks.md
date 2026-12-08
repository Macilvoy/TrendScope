# Tasks

Retroactive record. Every item below was completed before this change existed. Verified 2026-12-08 against commit `669349e` and the working tree.

## 1. Benchmark harness (v1)

- [x] Add runner `benchmarks/local_llm/runner/run_benchmark.py`.
- [x] Add scorer `benchmarks/local_llm/runner/score_results.py`.
- [x] Add task definitions: agent, coding, memory, reasoning, structured_output, trendscope (`benchmarks/local_llm/tasks/*.jsonl`).
- [x] Add benchmark config (`benchmarks/local_llm/config/benchmark.json`).

## 2. Benchmark toolchain (v2)

- [x] Add extended runner `benchmarks/local_llm/v2/runner/run_benchmark.py` with Codex app-server and Antigravity support.
- [x] Add historical and imported-report rescore scripts (`rescore_historical.py`, `rescore_imported_webchat.py`, `rescore_webchat_reports.py`).
- [x] Add dashboard builder and server (`benchmarks/local_llm/v2/dashboard/`).
- [x] Add manual benchmark prompt export/import scripts (`benchmarks/local_llm/v2/manual_benchmark/`).
- [x] Add benchmark tests (`benchmarks/local_llm/v2/tests/`).

## 3. Data hygiene

- [x] Ignore generated results, imported runs, responses, dashboard HTML output, and manual backups in `.gitignore` (commit `669349e`).

## 4. Tracking closure

- [x] Mark the benchmark workstream finished (2026-12-08).