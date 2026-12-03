"""Single-command reproducible pipeline for Lab 19 (Task T025).

Runs verification, deduplication, rejection export, and metrics computation
over saved raw runs without calling any model API.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.verifier_pipeline.build_dataset import build_dataset
from src.verifier_pipeline.metrics import compute_metrics


def run_pipeline(
    tasks_path: Path,
    runs_path: Path,
    out_dir: Path = Path("data"),
    metrics_out: Path = Path("reports/metrics.json"),
) -> dict[str, Any]:
    """Execute verify -> dedupe -> export -> metrics end-to-end."""
    if not tasks_path.is_file():
        raise FileNotFoundError(f"Tasks file not found: {tasks_path}")
    if not runs_path.is_file():
        raise FileNotFoundError(f"Raw runs file not found: {runs_path}")

    summary = build_dataset(tasks_path, runs_path, out_dir)
    metrics = compute_metrics(
        tasks_path=tasks_path,
        verified_path=Path(summary["verified_path"]),
        dataset_path=Path(summary["dataset_path"]),
        out_path=metrics_out,
    )
    return {"summary": summary, "metrics": metrics}


def _print_summary(metrics: dict[str, Any], out_dir: Path, metrics_out: Path) -> None:
    print("=== Lab 19 Pipeline Summary ===")
    print(f"Verifier version : {metrics['verifier_version']}")
    print(f"Model            : {metrics['model']} (temp={metrics['temperature']})")
    print(
        f"Tasks            : {metrics['total_tasks']} "
        f"(mixed={metrics['tasks_mixed_signal']}, "
        f"all_pass={metrics['tasks_all_pass']}, "
        f"all_fail={metrics['tasks_all_fail']}, "
        f"unrun={metrics['tasks_unrun']})"
    )
    print(
        f"Runs             : {metrics['total_runs']} "
        f"(PASS={metrics['pass_count']}, FAIL={metrics['fail_count']}, "
        f"errors={metrics['error_runs']})"
    )
    print(f"Pass rate        : {metrics['pass_rate']:.2%}")
    print(
        f"Kept after dedupe: {metrics['kept_after_dedupe']} "
        f"(dropped {metrics['duplicates_dropped']} duplicates)"
    )
    print("Fail reasons     :", json.dumps(metrics["fail_reasons_breakdown"], ensure_ascii=False))
    print(f"Outputs          : {out_dir / 'dataset.jsonl'}, {out_dir / 'rejected_samples.jsonl'}, {metrics_out}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reproduce Lab 19 dataset verification, filtering, and metrics."
    )
    parser.add_argument("--tasks", type=Path, default=Path("data/tasks.json"))
    parser.add_argument("--runs", type=Path, default=Path("data/raw_runs.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument(
        "--metrics-out", type=Path, default=Path("reports/metrics.json")
    )
    args = parser.parse_args()

    result = run_pipeline(args.tasks, args.runs, args.out_dir, args.metrics_out)
    _print_summary(result["metrics"], args.out_dir, args.metrics_out)


if __name__ == "__main__":
    main()
