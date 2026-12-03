import json

import pytest

from . import task_gen
from .env import GridEnvironment
from .reference_solver import solve


def test_batch_defaults_are_reproducible_and_all_routes_are_legal(tmp_path):
    output = tmp_path / "tasks.json"
    task_gen.main(["--output", str(output)])
    first_bytes = output.read_bytes()
    task_gen.main(["--output", str(output)])
    assert output.read_bytes() == first_bytes

    tasks = json.loads(first_bytes)
    assert [task["seed"] for task in tasks] == list(range(40))
    assert len({task["task_id"] for task in tasks}) == 40
    assert len({tuple(task["spec"]["grid"]) for task in tasks}) == 40
    assert {task["difficulty"] for task in tasks} == {"easy", "medium", "hard"}

    for task in tasks:
        spec = task["spec"]
        truth = task["ground_truth"]
        route = truth["reference_solution"]
        prompt = task["prompt"]
        assert spec["domain"] == "grid_pathfinding_v1"
        assert spec["actions"] == ["U", "D", "L", "R"]
        assert len(route) == truth["optimal_steps"] < spec["max_steps"]
        assert solve(spec) == route
        assert "\n".join(spec["grid"]) in prompt
        assert str(spec["max_steps"]) in prompt
        assert prompt.count("ANSWER:") == 1
        assert json.dumps(route) not in prompt
        assert json.dumps(route, separators=(",", ":")) not in prompt
        assert str(truth["optimal_steps"]) not in prompt.split()

        env = GridEnvironment(task)
        for action in route:
            assert env.step(action)["valid"] is True
        assert env.final_state["terminated_reason"] == "reached_goal"


def test_same_seed_produces_the_same_task_in_different_batches(tmp_path):
    output = tmp_path / "new" / "tasks.json"
    task_gen.main(["--start-seed", "7", "--count", "2", "--output", str(output)])

    assert json.loads(output.read_text(encoding="utf-8")) == [
        task_gen.generate_task(7),
        task_gen.generate_task(8),
    ]


def test_generator_retries_a_candidate_with_no_solution(monkeypatch):
    grids_seen = []

    def reject_first_candidate(spec):
        grids_seen.append(spec["grid"])
        if len(grids_seen) == 1:
            return None
        return solve(spec)

    monkeypatch.setattr(task_gen, "solve", reject_first_candidate)
    task = task_gen.generate_task(9)

    assert len(grids_seen) >= 2
    assert task["spec"]["grid"] != grids_seen[0]


def test_failed_generation_preserves_the_existing_output(tmp_path, monkeypatch):
    output = tmp_path / "tasks.json"
    output.write_text("existing data", encoding="utf-8")
    monkeypatch.setattr(task_gen, "solve", lambda spec: None)

    with pytest.raises(SystemExit) as failure:
        task_gen.main(["--count", "1", "--output", str(output)])

    assert failure.value.code == 2
    assert output.read_text(encoding="utf-8") == "existing data"


def test_interrupted_write_preserves_output_and_cleans_up_tmp_file(tmp_path, monkeypatch):
    output = tmp_path / "tasks.json"
    output.write_text("existing data", encoding="utf-8")

    def fail_during_write(tasks, file, **options):
        file.write("[")
        raise OSError("simulated write failure")

    monkeypatch.setattr(task_gen.json, "dump", fail_during_write)

    with pytest.raises(SystemExit) as failure:
        task_gen.main(["--count", "1", "--output", str(output)])

    assert failure.value.code == 2
    assert output.read_text(encoding="utf-8") == "existing data"
    assert list(tmp_path.iterdir()) == [output]
