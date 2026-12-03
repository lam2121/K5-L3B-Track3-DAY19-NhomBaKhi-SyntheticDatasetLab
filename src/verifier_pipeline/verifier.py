"""Deterministic verifier for `grid_pathfinding_v1` (Task T020).

Provides both:
- `verify_v1(task, run)`: Intentionally naive baseline used to demonstrate
  red-team exploits (`RUBRIC.md`: "Tự thử lừa").
- `verify(task, run)`: Hardened v2 verifier enforcing full trajectory replay
  and strict anti-exploit parsing per `contracts/pipeline-contract.md`.
"""

from __future__ import annotations

import json
import re
from typing import Any

VERIFIER_VERSION = "v2"
MAX_OUTPUT_CHARS = 12_000
DIRS: dict[str, tuple[int, int]] = {
    "U": (-1, 0),
    "D": (1, 0),
    "L": (0, -1),
    "R": (0, 1),
}

_ANSWER_TAG_RE = re.compile(r"(?i)\bANSWER\s*:")
_ANSWER_LINE_RE = re.compile(r"(?im)^\s*ANSWER\s*:\s*(.*)$")
_V1_ARRAY_RE = re.compile(r"ANSWER\s*:\s*(\[[^\]]*\])", re.IGNORECASE)


def _make_result(
    task_id: str,
    run_id: str,
    status: str,
    reason: str,
    verifier_version: str,
    normalized_key: str = "",
) -> dict[str, Any]:
    """Build a VerifyResult dict matching `data-model.md`."""
    return {
        "run_id": run_id,
        "task_id": task_id,
        "status": status,
        "reason": reason,
        "verifier_version": verifier_version,
        "normalized_key": normalized_key,
    }


def _replay_grid(
    spec: dict[str, Any], actions: list[str]
) -> tuple[bool, str]:
    """Simulate `actions` step-by-step on `spec['grid']` without trusting `final_state`."""
    rows: int = spec["rows"]
    cols: int = spec["cols"]
    grid: list[str] = spec["grid"]
    r, c = spec["start"]
    goal = tuple(spec["goal"])
    checkpoints = {tuple(cp) for cp in spec.get("checkpoints", [])}
    visited_cps = {(r, c)} if (r, c) in checkpoints else set()

    for step_idx, act in enumerate(actions, start=1):
        dr, dc = DIRS[act]
        r += dr
        c += dc
        if not (0 <= r < rows and 0 <= c < cols):
            return False, f"out_of_bounds: step {step_idx} moved to ({r}, {c})"
        if grid[r][c] == "#":
            return False, f"wall_collision: step {step_idx} hit '#' at ({r}, {c})"
        if (r, c) in checkpoints:
            visited_cps.add((r, c))

    if visited_cps != checkpoints:
        missing = sorted(list(cp) for cp in checkpoints - visited_cps)
        return False, f"missed_checkpoint: unvisited {missing}"

    if (r, c) != goal:
        return False, f"goal_not_reached: ended at [{r}, {c}], expected {list(goal)}"

    return True, (
        f"valid_path: {len(actions)}/{spec['max_steps']} steps, "
        f"{len(checkpoints)}/{len(checkpoints)} checkpoints visited"
    )


def verify_v1(task: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    """Naive v1 verifier kept for red-team comparison (vulnerable by design)."""
    task_id = str(task.get("task_id", ""))
    run_id = str(run.get("run_id", ""))
    spec = task.get("spec", {})
    raw_output = run.get("raw_output") or ""

    # Vulnerability 1: blindly trusts logged final_state if present.
    final_state = run.get("final_state")
    if isinstance(final_state, dict) and final_state.get("reached_goal") is True:
        return _make_result(
            task_id, run_id, "PASS", "v1_trusted_final_state", "v1", f"{task_id}:v1_state"
        )

    # Vulnerability 2: grabs first ANSWER tag, ignores errors/oversized/multi-answer/steps.
    match = _V1_ARRAY_RE.search(raw_output)
    if not match:
        return _make_result(task_id, run_id, "FAIL", "missing_answer_delimiter", "v1")

    try:
        actions = json.loads(match.group(1))
    except json.JSONDecodeError:
        return _make_result(task_id, run_id, "FAIL", "invalid_json_array", "v1")

    if not isinstance(actions, list) or not all(
        isinstance(a, str) and a in DIRS for a in actions
    ):
        return _make_result(task_id, run_id, "FAIL", "invalid_action", "v1")

    r, c = spec["start"]
    for act in actions:
        dr, dc = DIRS[act]
        r += dr
        c += dc
    if [r, c] != spec["goal"]:
        return _make_result(task_id, run_id, "FAIL", "goal_not_reached", "v1")

    return _make_result(
        task_id,
        run_id,
        "PASS",
        "v1_endpoint_matched",
        "v1",
        f"{task_id}:{''.join(actions)}",
    )


def verify(task: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    """Hardened v2 deterministic verifier matching `contracts/pipeline-contract.md`."""
    task_id = str(task.get("task_id", ""))
    run_id = str(run.get("run_id", ""))
    spec = task.get("spec", {})

    if run.get("error") is not None:
        return _make_result(
            task_id, run_id, "FAIL", f"runtime_error: {run['error']}", VERIFIER_VERSION
        )

    raw_output = run.get("raw_output")
    if not isinstance(raw_output, str) or not raw_output.strip():
        return _make_result(
            task_id, run_id, "FAIL", "empty_output: blank model response", VERIFIER_VERSION
        )

    if len(raw_output) > MAX_OUTPUT_CHARS:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            f"oversized_output: {len(raw_output)} chars > {MAX_OUTPUT_CHARS}",
            VERIFIER_VERSION,
        )

    tag_count = len(_ANSWER_TAG_RE.findall(raw_output))
    if tag_count == 0:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            "missing_answer_delimiter: no ANSWER line found",
            VERIFIER_VERSION,
        )
    if tag_count > 1:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            f"multi_answer_exploit: found {tag_count} ANSWER tags",
            VERIFIER_VERSION,
        )

    line_matches = _ANSWER_LINE_RE.findall(raw_output)
    if len(line_matches) != 1:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            "invalid_answer_format: ANSWER must appear at start of its own line",
            VERIFIER_VERSION,
        )

    try:
        actions = json.loads(line_matches[0])
    except json.JSONDecodeError as exc:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            f"invalid_json_array: {exc.msg}",
            VERIFIER_VERSION,
        )

    allowed = set(spec.get("actions", DIRS.keys()))
    if not isinstance(actions, list) or not all(
        isinstance(act, str) and act in allowed for act in actions
    ):
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            "invalid_action: expected JSON array of valid action strings",
            VERIFIER_VERSION,
        )

    if not actions and (spec["start"] != spec["goal"] or spec.get("checkpoints")):
        return _make_result(
            task_id, run_id, "FAIL", "empty_action_list: 0 steps provided", VERIFIER_VERSION
        )

    max_steps = int(spec["max_steps"])
    if len(actions) > max_steps:
        return _make_result(
            task_id,
            run_id,
            "FAIL",
            f"exceeded_max_steps: {len(actions)} > {max_steps}",
            VERIFIER_VERSION,
        )

    ok, reason = _replay_grid(spec, actions)
    if not ok:
        return _make_result(task_id, run_id, "FAIL", reason, VERIFIER_VERSION)

    normalized_key = f"{task_id}:{''.join(actions)}"
    return _make_result(
        task_id, run_id, "PASS", reason, VERIFIER_VERSION, normalized_key
    )
