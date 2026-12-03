"""Deterministic replay of a grid pathfinding task."""

from collections.abc import Sequence


type Position = tuple[int, int]

ACTION_DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}


def next_position(grid: Sequence[str], pos: Position, action: str) -> Position | None:
    """Return the destination of a known action, or None for a blocked move."""
    row_offset, col_offset = ACTION_DELTAS[action]
    row = pos[0] + row_offset
    col = pos[1] + col_offset
    if 0 <= row < len(grid) and 0 <= col < len(grid[row]) and grid[row][col] != "#":
        return row, col
    return None


class GridEnvironment:
    """Replay an existing Task for its seed, emitting RawRun-compatible records."""

    def __init__(self, task: dict):
        spec = task["spec"]
        self.actions = tuple(spec["actions"])
        self._seed = task["seed"]
        self._grid = tuple(spec["grid"])
        self._start = tuple(spec["start"])
        self._goal = tuple(spec["goal"])
        self._checkpoints = {tuple(point) for point in spec["checkpoints"]}
        self._max_steps = spec["max_steps"]
        self.reset(self._seed)

    def reset(self, seed: int) -> dict:
        """Start a fresh rollout of the loaded task."""
        if seed != self._seed:
            raise ValueError(f"Expected task seed {self._seed}, got {seed}")
        self._pos = self._start
        self._collected: set[Position] = set()
        self._steps_taken = 0
        self._terminated_reason = None
        return self.final_state

    @property
    def final_state(self) -> dict:
        """Return a snapshot; reached_goal reports position, not checkpoint success."""
        return {
            "pos": list(self._pos),
            "collected": [list(point) for point in sorted(self._collected)],
            "steps_taken": self._steps_taken,
            "reached_goal": self._pos == self._goal,
            "terminated_reason": self._terminated_reason,
        }

    def step(self, action: str) -> dict:
        """Apply one action and return its trace; a terminal rollout must be reset."""
        if self._terminated_reason is not None:
            raise RuntimeError(f"Rollout has terminated: {self._terminated_reason}")

        self._steps_taken += 1
        destination = None
        if action not in self.actions:
            self._terminated_reason = "invalid_action"
        elif (destination := next_position(self._grid, self._pos, action)) is None:
            self._terminated_reason = "wall_collision"
        else:
            self._pos = destination
            if destination in self._checkpoints:
                self._collected.add(destination)

            if destination == self._goal:
                self._terminated_reason = (
                    "reached_goal" if self._collected == self._checkpoints else "missed_checkpoint"
                )
            elif self._steps_taken == self._max_steps:
                self._terminated_reason = "step_budget_exhausted"

        state = self.final_state
        return {
            "step": state["steps_taken"],
            "action": action,
            "pos": state["pos"],
            "collected": state["collected"],
            "valid": destination is not None,
        }
