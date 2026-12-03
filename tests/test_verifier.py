"""Red-team and unit tests for `src/verifier_pipeline/verifier.py` (Tasks T021-T022)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from src.verifier_pipeline.verifier import verify, verify_v1

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


@pytest.fixture(scope="module")
def sample_tasks() -> dict[str, dict]:
    with (FIXTURES / "sample_tasks.json").open(encoding="utf-8") as f:
        return {t["task_id"]: t for t in json.load(f)}


@pytest.fixture(scope="module")
def mock_runs() -> dict[str, dict]:
    with (FIXTURES / "mock_runs.jsonl").open(encoding="utf-8") as f:
        return {r["run_id"]: r for r in (json.loads(line) for line in f if line.strip())}


def _make_run(task: dict, raw_output: str, **overrides) -> dict:
    run = {
        "run_id": "test_run",
        "task_id": task["task_id"],
        "seed": task["seed"],
        "rollout_idx": 0,
        "model": "test-model",
        "temperature": 0.7,
        "prompt": task["prompt"],
        "raw_output": raw_output,
        "steps": [],
        "final_state": None,
        "error": None,
        "latency_ms": 100,
    }
    run.update(overrides)
    return run


# --- 1. Valid PASS cases & normalized_key consistency ---

def test_valid_mock_runs_pass(sample_tasks, mock_runs):
    for rid in ("m_pass_01", "m_pass_dup", "m_pass_02"):
        run = mock_runs[rid]
        res = verify(sample_tasks[run["task_id"]], run)
        assert res["status"] == "PASS", f"{rid} unexpectedly failed: {res}"
        assert res["verifier_version"] == "v3"
        assert res["normalized_key"]

    # Identical action sequence on same task must yield identical normalized_key for dedupe
    k1 = verify(sample_tasks["t_sample_01"], mock_runs["m_pass_01"])["normalized_key"]
    k2 = verify(sample_tasks["t_sample_01"], mock_runs["m_pass_dup"])["normalized_key"]
    assert k1 == k2


def test_prose_with_lowercase_answer_colon_does_not_false_fail(sample_tasks):
    """Reasoning text containing 'the answer: ...' before final ANSWER line must PASS."""
    task = sample_tasks["t_sample_01"]
    sol = json.dumps(task["ground_truth"]["reference_solution"])
    run = _make_run(
        task,
        f"Let's find the answer: move right to K then down to G.\nANSWER: {sol}",
    )
    res = verify(task, run)
    assert res["status"] == "PASS", res


# --- 2. Red-team demonstration: v1 fails (gets fooled), v2 catches every exploit ---

@pytest.mark.parametrize(
    ("run_id", "expected_reason_prefix"),
    [
        ("m_fail_shortcut_no_k", "missed_checkpoint"),
        ("m_fail_wall_hit", "wall_collision"),
        ("m_fail_exceed_steps", "exceeded_max_steps"),
        ("m_exploit_multi_answer", "multi_answer_exploit"),
        ("m_exploit_forged_final_state", "missed_checkpoint"),
        ("m_fail_runtime_error", "runtime_error"),
        ("m_exploit_oversized", "oversized_output"),
    ],
)
def test_v1_fooled_but_v2_blocks_mock_exploits(
    sample_tasks, mock_runs, run_id, expected_reason_prefix
):
    run = mock_runs[run_id]
    task = sample_tasks[run["task_id"]]

    # Documented v1 weakness: naive verifier wrongly accepts all 7 invalid/exploit runs
    v1_res = verify_v1(task, run)
    assert v1_res["status"] == "PASS"

    # Hardened v2 rejects every single one with an explicit reason
    v2_res = verify(task, run)
    assert v2_res["status"] == "FAIL"
    assert v2_res["reason"].startswith(expected_reason_prefix)


# --- 3. Additional adversarial & boundary cases (8-trap checklist) ---

def test_out_of_bounds_fails(sample_tasks):
    task = sample_tasks["t_sample_01"]
    run = _make_run(task, 'ANSWER: ["U", "R"]')
    res = verify(task, run)
    assert res["status"] == "FAIL"
    assert res["reason"].startswith("out_of_bounds")


def test_inline_multi_answer_on_same_line_fails(sample_tasks):
    task = sample_tasks["t_sample_01"]
    sol = json.dumps(task["ground_truth"]["reference_solution"])
    run = _make_run(task, f'ANSWER: {sol} or answer: ["D", "D"]')
    res = verify(task, run)
    assert res["status"] == "FAIL"
    assert res["reason"].startswith("multi_answer_exploit")


def test_empty_action_list_and_empty_output_fail(sample_tasks, mock_runs):
    task = sample_tasks["t_sample_01"]
    assert verify(task, mock_runs["m_fail_empty"])["status"] == "FAIL"

    empty_list = _make_run(task, "ANSWER: []")
    res = verify(task, empty_list)
    assert res["status"] == "FAIL"
    assert res["reason"].startswith("empty_action_list")


def test_invalid_action_types_and_bad_json_fail(sample_tasks):
    task = sample_tasks["t_sample_01"]
    for bad_output in (
        "ANSWER: [1, 2, 3]",
        'ANSWER: ["UP", "RIGHT"]',
        'ANSWER: {"moves": ["R"]}',
        "ANSWER: not-json",
        "No delimiter at all",
        'Inline prose before ANSWER: ["R"]',
    ):
        res = verify(task, _make_run(task, bad_output))
        assert res["status"] == "FAIL", f"Should fail for: {bad_output}"


def test_prompt_echo_does_not_pass_and_inputs_not_mutated(sample_tasks):
    task = sample_tasks["t_sample_03"]
    task_before = copy.deepcopy(task)
    run = _make_run(task, task["prompt"])
    run_before = copy.deepcopy(run)

    res = verify(task, run)
    assert res["status"] == "FAIL"
    assert task == task_before
    assert run == run_before


def test_entering_goal_before_checkpoints_fails():
    """Entering G before visiting all K must fail immediately per 'visit K before G'."""
    task = {
        "task_id": "t_early_g",
        "seed": 999,
        "prompt": "",
        "spec": {
            "domain": "grid_pathfinding_v1",
            "rows": 3,
            "cols": 3,
            "grid": ["S.G", "...", "..K"],
            "start": [0, 0],
            "goal": [0, 2],
            "checkpoints": [[2, 2]],
            "actions": ["U", "D", "L", "R"],
            "max_steps": 10,
        },
    }
    # Step 2 lands on G=(0,2) before collecting K=(2,2), then loops down and back
    run = _make_run(task, 'ANSWER: ["R", "R", "D", "D", "U", "U"]')
    res = verify(task, run)
    assert res["status"] == "FAIL"
    assert res["reason"].startswith("missed_checkpoint")


def test_trailing_moves_after_goal_fails(sample_tasks):
    """Extra moves after reaching G (even returning to G within max_steps) must fail."""
    task = sample_tasks["t_sample_01"]
    sol = task["ground_truth"]["reference_solution"]
    run = _make_run(task, "ANSWER: " + json.dumps(sol + ["L", "R"]))
    res = verify(task, run)
    assert res["status"] == "FAIL"
    assert res["reason"].startswith("moves_after_goal")
