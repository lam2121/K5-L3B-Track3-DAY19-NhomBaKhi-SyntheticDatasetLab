import json
from pathlib import Path

import pytest

from .env import GridEnvironment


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
