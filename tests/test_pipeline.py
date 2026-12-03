"""End-to-end pipeline and CLI tests against mock fixtures (Task T026)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from reproduce import run_pipeline

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def _read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def test_end_to_end_pipeline_on_fixtures(tmp_path: Path):
    out_dir = tmp_path / "data"
    metrics_path = tmp_path / "reports" / "metrics.json"

    result = run_pipeline(
        tasks_path=FIXTURES / "sample_tasks.json",
        runs_path=FIXTURES / "mock_runs.jsonl",
        out_dir=out_dir,
        metrics_out=metrics_path,
    )

    verified = _read_jsonl(out_dir / "verified_runs.jsonl")
    kept = _read_jsonl(out_dir / "dataset.jsonl")
    rejected = _read_jsonl(out_dir / "rejected_samples.jsonl")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    assert result["metrics"] == metrics
    assert len(verified) == 11
    assert len(kept) == 2
    assert len(rejected) == 8

    assert metrics["total_tasks"] == 4
    assert metrics["tasks_unrun"] == 2
    assert metrics["tasks_mixed_signal"] == 2
    assert metrics["total_runs"] == 11
    assert metrics["pass_count"] == 3
    assert metrics["fail_count"] == 8
    assert metrics["error_runs"] == 1
    assert metrics["kept_after_dedupe"] == 2
    assert metrics["duplicates_dropped"] == 1
    assert metrics["pass_rate"] == 0.2727
    assert sum(metrics["fail_reasons_breakdown"].values()) == 8

    kept_ids = {r["run_id"] for r in kept}
    assert kept_ids == {"m_pass_01", "m_pass_02"}
    for rec in kept:
        assert set(rec.keys()) == {
            "run_id",
            "task_id",
            "prompt",
            "raw_output",
            "steps",
            "extracted_answer",
            "model",
            "verifier_version",
        }
        assert isinstance(rec["extracted_answer"], list) and rec["extracted_answer"]

    for rec in rejected:
        assert rec["status"] == "FAIL"
        assert rec["reason"]


def test_unknown_task_id_raises_value_error(tmp_path: Path):
    bad_runs = tmp_path / "bad_runs.jsonl"
    bad_runs.write_text(
        json.dumps({"run_id": "bad_1", "task_id": "missing_task", "raw_output": ""})
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unknown task_id"):
        run_pipeline(
            tasks_path=FIXTURES / "sample_tasks.json",
            runs_path=bad_runs,
            out_dir=tmp_path / "out",
            metrics_out=tmp_path / "metrics.json",
        )


def test_duplicate_task_id_raises_value_error(tmp_path: Path):
    tasks = json.loads((FIXTURES / "sample_tasks.json").read_text(encoding="utf-8"))
    dup_tasks = tmp_path / "dup_tasks.json"
    dup_tasks.write_text(json.dumps([tasks[0], tasks[0]]), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate task_id"):
        run_pipeline(
            tasks_path=dup_tasks,
            runs_path=FIXTURES / "mock_runs.jsonl",
            out_dir=tmp_path / "out",
            metrics_out=tmp_path / "metrics.json",
        )


def test_reproduce_cli_subprocess(tmp_path: Path):
    out_dir = tmp_path / "cli_data"
    metrics_path = tmp_path / "cli_metrics.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "reproduce.py"),
            "--tasks",
            str(FIXTURES / "sample_tasks.json"),
            "--runs",
            str(FIXTURES / "mock_runs.jsonl"),
            "--out-dir",
            str(out_dir),
            "--metrics-out",
            str(metrics_path),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Lab 19 Pipeline Summary" in proc.stdout
    assert "Pass rate        : 27.27%" in proc.stdout
    assert metrics_path.is_file()
