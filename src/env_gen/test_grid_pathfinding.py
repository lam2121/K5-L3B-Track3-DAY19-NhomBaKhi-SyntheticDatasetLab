import json
from pathlib import Path

import pytest

from .env import GridEnvironment
from .reference_solver import solve


FIXTURE_FILE = Path(__file__).resolve().parents[2] / "fixtures" / "sample_tasks.json"
SAMPLE_TASKS = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))


def make_task(grid, start, goal, checkpoints, max_steps):
    return {
        "seed": 21,
        "spec": {
            "grid": grid,
            "rows": len(grid),
            "cols": len(grid[0]),
            "start": start,
            "goal": goal,
            "checkpoints": checkpoints,
            "actions": ["U", "D", "L", "R"],
            "max_steps": max_steps,
        },
    }


@pytest.mark.parametrize("task", SAMPLE_TASKS, ids=lambda task: task["task_id"])
def test_reference_fixture_reaches_goal_with_all_checkpoints(task):
    env = GridEnvironment(task)
    initial = env.reset(task["seed"])
    assert initial["pos"] == task["spec"]["start"]
    assert initial["collected"] == []

    for index, action in enumerate(task["ground_truth"]["reference_solution"], 1):
        step = env.step(action)
        assert step["step"] == index
        assert step["action"] == action
        assert step["valid"] is True

    assert env.final_state == {
        "pos": task["spec"]["goal"],
        "collected": sorted(task["spec"]["checkpoints"]),
        "steps_taken": task["ground_truth"]["optimal_steps"],
        "reached_goal": True,
        "terminated_reason": "reached_goal",
    }
    with pytest.raises(RuntimeError, match="terminated"):
        env.step("L")
    assert env.reset(task["seed"]) == initial


@pytest.mark.parametrize(
    "action, reason", [("R", "wall_collision"), ("U", "wall_collision"), ("X", "invalid_action")]
)
def test_invalid_move_terminates_without_moving(action, reason):
    env = GridEnvironment(make_task(["S#G"], [0, 0], [0, 2], [], 4))

    assert env.step(action) == {
        "step": 1,
        "action": action,
        "pos": [0, 0],
        "collected": [],
        "valid": False,
    }
    assert env.final_state["terminated_reason"] == reason


def test_reaching_goal_without_checkpoint_terminates_with_missed_checkpoint():
    env = GridEnvironment(make_task(["SG", "K."], [0, 0], [0, 1], [[1, 0]], 4))

    assert env.step("R")["valid"] is True
    assert env.final_state["reached_goal"] is True
    assert env.final_state["terminated_reason"] == "missed_checkpoint"


def test_step_budget_terminates_a_run_before_the_goal():
    env = GridEnvironment(make_task(["S.G"], [0, 0], [0, 2], [], 1))

    env.step("R")
    assert env.final_state["terminated_reason"] == "step_budget_exhausted"


def test_reset_requires_the_loaded_task_seed():
    env = GridEnvironment(SAMPLE_TASKS[0])

    with pytest.raises(ValueError, match="seed"):
        env.reset(-1)


@pytest.mark.parametrize("task", SAMPLE_TASKS, ids=lambda task: task["task_id"])
def test_solver_finds_the_optimal_distance_for_every_fixture(task):
    solution = solve(task["spec"])

    assert solution is not None
    assert len(solution) == task["ground_truth"]["optimal_steps"]
    env = GridEnvironment(task)
    for action in solution:
        assert env.step(action)["valid"] is True
    assert env.final_state["terminated_reason"] == "reached_goal"


def test_solver_can_revisit_a_position_after_collecting_a_checkpoint():
    task = make_task(["##K##", "S...G"], [1, 0], [1, 4], [[0, 2]], 6)

    assert solve(task["spec"]) == list("RRUDRR")


@pytest.mark.parametrize(
    "task",
    [
        make_task(["S#G"], [0, 0], [0, 2], [], 4),
        make_task(["SGK"], [0, 0], [0, 1], [[0, 2]], 4),
        make_task(["S.G"], [0, 0], [0, 2], [], 1),
    ],
    ids=["walled_off", "checkpoint_after_goal", "over_budget"],
)
def test_solver_returns_none_when_no_legal_path_fits(task):
    assert solve(task["spec"]) is None


def test_solver_can_find_a_deterministic_optimum_before_a_budget_is_set():
    spec = make_task(["S.", ".G"], [0, 0], [1, 1], [], 2)["spec"]
    del spec["max_steps"]

    assert solve(spec) == ["D", "R"]
