"""Reproducible dataset metrics calculator (Task T024)."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from src.verifier_pipeline.build_dataset import load_tasks


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records


def _collapse_single_or_list(values: list[Any], default: Any = None) -> Any:
    unique = []
    for v in values:
        if v not in unique:
            unique.append(v)
    if not unique:
        return default
    return unique[0] if len(unique) == 1 else unique


def compute_metrics(
    tasks_path: Path,
    verified_path: Path,
    dataset_path: Path,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Compute exact pipeline counts from tasks, verified runs, and kept dataset."""
    tasks = load_tasks(tasks_path)
    verified = _load_jsonl(verified_path)
    kept = _load_jsonl(dataset_path)

    per_task_statuses: dict[str, list[str]] = defaultdict(list)
    fail_reasons: Counter[str] = Counter()
    models: list[str] = []
    temps: list[Any] = []
    versions: list[str] = []
    error_runs = 0
    pass_count = 0

    for rec in verified:
        tid = rec["task_id"]
        status = rec["status"]
        per_task_statuses[tid].append(status)

        if rec.get("model"):
            models.append(str(rec["model"]))
        if rec.get("temperature") is not None:
            temps.append(rec["temperature"])
        if rec.get("verifier_version"):
            versions.append(str(rec["verifier_version"]))
        if rec.get("error") is not None:
            error_runs += 1

        if status == "PASS":
            pass_count += 1
        else:
            reason = str(rec.get("reason", "unknown"))
            category = reason.split(":", 1)[0].strip() or "unknown"
            fail_reasons[category] += 1

    total_runs = len(verified)
    fail_count = total_runs - pass_count
    kept_after_dedupe = len(kept)

    tasks_all_pass = 0
    tasks_all_fail = 0
    tasks_mixed_signal = 0
    tasks_at_least_one_pass = 0
    tasks_unrun = 0
    rollout_counts: list[int] = []

    for tid in tasks:
        statuses = per_task_statuses.get(tid, [])
        if not statuses:
            tasks_unrun += 1
            continue
        rollout_counts.append(len(statuses))
        n_pass = sum(1 for s in statuses if s == "PASS")
        if n_pass > 0:
            tasks_at_least_one_pass += 1
        if n_pass == len(statuses):
            tasks_all_pass += 1
        elif n_pass == 0:
            tasks_all_fail += 1
        else:
            tasks_mixed_signal += 1

    if not rollout_counts:
        rollouts_per_task: int | float = 0
    elif len(set(rollout_counts)) == 1:
        rollouts_per_task = rollout_counts[0]
    else:
        rollouts_per_task = round(sum(rollout_counts) / len(rollout_counts), 2)

    metrics: dict[str, Any] = {
        "verifier_version": _collapse_single_or_list(versions, "unknown"),
        "model": _collapse_single_or_list(models, ""),
        "temperature": _collapse_single_or_list(temps, None),
        "total_tasks": len(tasks),
        "tasks_unrun": tasks_unrun,
        "rollouts_per_task": rollouts_per_task,
        "total_runs": total_runs,
        "error_runs": error_runs,
        "pass_count": pass_count,
        "fail_count": fail_count,
        "pass_rate": round(pass_count / total_runs, 4) if total_runs else 0.0,
        "kept_after_dedupe": kept_after_dedupe,
        "duplicates_dropped": pass_count - kept_after_dedupe,
        "tasks_at_least_one_pass": tasks_at_least_one_pass,
        "tasks_all_pass": tasks_all_pass,
        "tasks_all_fail": tasks_all_fail,
        "tasks_mixed_signal": tasks_mixed_signal,
        "fail_reasons_breakdown": dict(fail_reasons.most_common()),
    }

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2, ensure_ascii=False)

    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute reproducible Lab 19 metrics.")
    parser.add_argument("--tasks", type=Path, default=Path("data/tasks.json"))
    parser.add_argument("--verified", type=Path, default=Path("data/verified_runs.jsonl"))
    parser.add_argument("--dataset", type=Path, default=Path("data/dataset.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("reports/metrics.json"))
    args = parser.parse_args()

    metrics = compute_metrics(args.tasks, args.verified, args.dataset, args.out)
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
