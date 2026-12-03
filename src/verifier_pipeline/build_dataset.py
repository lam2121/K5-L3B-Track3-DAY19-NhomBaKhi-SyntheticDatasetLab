"""Batch grading, deduplication, and dataset splitting (Task T023)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.verifier_pipeline.verifier import extract_actions, verify


def load_tasks(tasks_path: Path) -> dict[str, dict[str, Any]]:
    """Load `tasks.json` and index by unique `task_id`."""
    with tasks_path.open(encoding="utf-8") as f:
        raw_tasks = json.load(f)
    if not isinstance(raw_tasks, list):
        raise ValueError(f"Expected JSON array in {tasks_path}")

    tasks: dict[str, dict[str, Any]] = {}
    for item in raw_tasks:
        tid = item.get("task_id")
        if not isinstance(tid, str) or not tid:
            raise ValueError(f"Task entry missing valid task_id in {tasks_path}")
        if tid in tasks:
            raise ValueError(f"Duplicate task_id '{tid}' in {tasks_path}")
        tasks[tid] = item
    return tasks


def load_runs(runs_path: Path) -> list[dict[str, Any]]:
    """Load non-empty JSONL lines from `raw_runs.jsonl`."""
    runs: list[dict[str, Any]] = []
    with runs_path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            obj = json.loads(stripped)
            if "run_id" not in obj or "task_id" not in obj:
                raise ValueError(
                    f"Line {line_no} in {runs_path} missing 'run_id' or 'task_id'"
                )
            runs.append(obj)
    return runs


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def build_dataset(
    tasks_path: Path, runs_path: Path, out_dir: Path
) -> dict[str, Any]:
    """Grade all raw runs, deduplicate PASS runs, and export dataset + rejections."""
    tasks = load_tasks(tasks_path)
    runs = load_runs(runs_path)

    verified_records: list[dict[str, Any]] = []
    kept_records: list[dict[str, Any]] = []
    rejected_records: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    pass_count = 0
    duplicates_dropped = 0

    for run in runs:
        tid = run["task_id"]
        if tid not in tasks:
            raise ValueError(
                f"Run '{run['run_id']}' references unknown task_id '{tid}'"
            )
        task = tasks[tid]
        res = verify(task, run)

        verified_records.append(
            {
                **res,
                "model": run.get("model", ""),
                "temperature": run.get("temperature"),
                "seed": run.get("seed", task.get("seed")),
                "rollout_idx": run.get("rollout_idx"),
                "error": run.get("error"),
                "latency_ms": run.get("latency_ms"),
            }
        )

        if res["status"] == "PASS":
            pass_count += 1
            key = res["normalized_key"]
            if key in seen_keys:
                duplicates_dropped += 1
                continue
            seen_keys.add(key)
            actions, _ = extract_actions(
                run.get("raw_output"), set(task["spec"].get("actions", []))
            )
            kept_records.append(
                {
                    "run_id": run["run_id"],
                    "task_id": tid,
                    "prompt": run.get("prompt", task["prompt"]),
                    "raw_output": run.get("raw_output", ""),
                    "steps": run.get("steps", []),
                    "extracted_answer": actions,
                    "model": run.get("model", ""),
                    "verifier_version": res["verifier_version"],
                }
            )
        else:
            rejected_records.append(
                {
                    "run_id": run["run_id"],
                    "task_id": tid,
                    "prompt": run.get("prompt", task["prompt"]),
                    "raw_output": run.get("raw_output", ""),
                    "status": "FAIL",
                    "reason": res["reason"],
                    "verifier_version": res["verifier_version"],
                }
            )

    verified_path = out_dir / "verified_runs.jsonl"
    dataset_path = out_dir / "dataset.jsonl"
    rejected_path = out_dir / "rejected_samples.jsonl"

    _write_jsonl(verified_path, verified_records)
    _write_jsonl(dataset_path, kept_records)
    _write_jsonl(rejected_path, rejected_records)

    return {
        "total_tasks": len(tasks),
        "total_runs": len(runs),
        "pass_count": pass_count,
        "fail_count": len(rejected_records),
        "kept_after_dedupe": len(kept_records),
        "duplicates_dropped": duplicates_dropped,
        "verified_path": str(verified_path),
        "dataset_path": str(dataset_path),
        "rejected_path": str(rejected_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade and filter raw dataset runs.")
    parser.add_argument("--tasks", type=Path, default=Path("data/tasks.json"))
    parser.add_argument("--runs", type=Path, default=Path("data/raw_runs.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    args = parser.parse_args()

    summary = build_dataset(args.tasks, args.runs, args.out_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
