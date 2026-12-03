"""Generate a reproducible JSON batch of solvable grid pathfinding tasks."""

import argparse
import json
import random
from pathlib import Path
from tempfile import NamedTemporaryFile

from .env import ACTION_DELTAS
from .reference_solver import solve


# Each profile defines the grid size, checkpoints, walls, minimum route, and slack.
PROFILES = (
    ("easy", 4, 1, 2, 5, 4),
    ("medium", 5, 1, 5, 9, 2),
    ("hard", 6, 2, 8, 13, 2),
)
MAX_CANDIDATES = 128


def _sample_spec(rng: random.Random, size: int, checkpoints: int, walls: int) -> dict:
    cells = [(row, col) for row in range(size) for col in range(size)]
    start, goal, *placed = rng.sample(cells, 2 + checkpoints + walls)
    keys = placed[:checkpoints]
    grid = [["."] * size for _ in range(size)]
    grid[start[0]][start[1]] = "S"
    grid[goal[0]][goal[1]] = "G"
    for row, col in keys:
        grid[row][col] = "K"
    for row, col in placed[checkpoints:]:
        grid[row][col] = "#"
    return {
        "domain": "grid_pathfinding_v1",
        "rows": size,
        "cols": size,
        "grid": ["".join(row) for row in grid],
        "start": list(start),
        "goal": list(goal),
        "checkpoints": [list(key) for key in sorted(keys)],
        "actions": list(ACTION_DELTAS),
    }


def _build_prompt(spec: dict) -> str:
    grid = "\n".join(spec["grid"])
    return (
        "Navigate the grid from S (start) to G (goal). Visit every K checkpoint in any order before G.\n"
        "Use U (up), D (down), L (left), or R (right) to move one cell at a time.\n"
        "You may revisit cells. Stay inside the grid, avoid # walls, and stop at G. Dots are open cells.\n"
        f"Use at most {spec['max_steps']} moves.\n"
        f"Grid:\n{grid}\n"
        "End with exactly one line in the following format. Replace the placeholder with your JSON array:\n"
        "ANSWER: <JSON array of moves>"
    )


def generate_task(seed: int) -> dict:
    """Derive a task and its verified shortest route from a nonnegative seed."""
    if seed < 0:
        raise ValueError("seed must be nonnegative")
    rng = random.Random(seed)
    difficulty, size, keys, walls, minimum_route, slack = PROFILES[seed % len(PROFILES)]
    for _ in range(MAX_CANDIDATES):
        spec = _sample_spec(rng, size, keys, walls)
        route = solve(spec)
        if route is None or len(route) < minimum_route:
            continue
        spec["max_steps"] = len(route) + slack
        return {
            "task_id": f"t_{seed + 1:04d}",
            "seed": seed,
            "difficulty": difficulty,
            "prompt": _build_prompt(spec),
            "spec": spec,
            "ground_truth": {"optimal_steps": len(route), "reference_solution": route},
        }
    raise RuntimeError(f"Could not find a solvable {difficulty} task for seed {seed}")


def _write_batch(output: Path, tasks: list[dict]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False
        ) as file:
            temporary = Path(file.name)
            json.dump(tasks, file, indent=2, ensure_ascii=False)
            file.write("\n")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(args: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=40, help="number of tasks (default: 40)")
    parser.add_argument("--start-seed", type=int, default=0, help="first seed (default: 0)")
    parser.add_argument("--output", type=Path, default=Path("data/tasks.json"), help="output JSON file")
    options = parser.parse_args(args)
    if options.count < 1 or options.start_seed < 0:
        parser.error("--count must be positive and --start-seed must be nonnegative")

    try:
        end_seed = options.start_seed + options.count
        tasks = [generate_task(seed) for seed in range(options.start_seed, end_seed)]
        _write_batch(options.output, tasks)
    except (OSError, RuntimeError) as error:
        parser.error(str(error))
    print(f"Wrote {len(tasks)} solvable tasks to {options.output}")


if __name__ == "__main__":
    main()
