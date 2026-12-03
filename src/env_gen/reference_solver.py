"""Shortest legal trajectories for grid_pathfinding_v1 tasks."""

from collections import deque

from .env import Position, next_position


type SearchState = tuple[Position, frozenset[Position]]


def solve(spec: dict) -> list[str] | None:
    """Find an optimal path within max_steps, or without a limit if unset."""
    grid = spec["grid"]
    goal = tuple(spec["goal"])
    checkpoints = frozenset(tuple(point) for point in spec["checkpoints"])
    budget = spec.get("max_steps")
    initial: SearchState = (tuple(spec["start"]), frozenset())
    queue = deque([(initial, 0)])
    parents: dict[SearchState, tuple[SearchState, str] | None] = {initial: None}

    while queue:
        state, distance = queue.popleft()
        pos, collected = state
        if pos == goal:
            if collected == checkpoints:
                path: list[str] = []
                while (parent := parents[state]) is not None:
                    state, action = parent
                    path.append(action)
                return path[::-1]
            continue

        if budget is not None and distance >= budget:
            continue

        for action in spec["actions"]:
            destination = next_position(grid, pos, action)
            if destination is None:
                continue
            next_collected = collected | {destination} if destination in checkpoints else collected
            next_state = (destination, next_collected)
            if next_state not in parents:
                parents[next_state] = (state, action)
                queue.append((next_state, distance + 1))

    return None
