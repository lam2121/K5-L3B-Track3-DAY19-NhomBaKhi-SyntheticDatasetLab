"""Collect Groq rollouts into a fresh RawRun JSONL file."""

import argparse
import json
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from math import isfinite
from pathlib import Path

import requests
from dotenv import dotenv_values

from .env import GridEnvironment
from .groq_client import DEFAULT_MODEL, ProviderError, complete


MAX_OUTPUT_CHARS = 12_000
MAX_RETRY_WAIT = 60
RATE_LIMIT_COOLDOWN = 10
DOTENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _parse_actions(raw_output: str, allowed: tuple[str, ...]) -> list[str] | None:
    if len(raw_output) > MAX_OUTPUT_CHARS or raw_output.count("ANSWER:") != 1:
        return None
    final_line = raw_output.rstrip().splitlines()[-1]
    if not final_line.startswith("ANSWER:"):
        return None
    try:
        actions = json.loads(final_line.removeprefix("ANSWER:"))
    except (ValueError, RecursionError):
        return None
    if isinstance(actions, list) and actions and all(action in allowed for action in actions):
        return actions
    return None


def _replay(env: GridEnvironment, seed: int, raw_output: str) -> tuple[list[dict], dict | None]:
    """Record executed steps only. The verifier grades the full raw answer independently."""
    actions = _parse_actions(raw_output, env.actions)
    if actions is None:
        return [], None

    state = env.reset(seed)
    steps = []
    for action in actions:
        steps.append(env.step(action))
        state = env.final_state
        if state["terminated_reason"] is not None:
            break
    return steps, state


def _record_attempt(
    task: dict,
    env: GridEnvironment,
    rollout_idx: int,
    request: Callable[[str], str],
    model: str,
    temperature: float,
) -> tuple[dict, ProviderError | None]:
    created_at = datetime.now(UTC).isoformat(timespec="seconds")
    started = time.perf_counter()
    failure = None
    try:
        raw_output = request(task["prompt"])
    except ProviderError as error:
        failure = error
        raw_output = error.raw_output
    except KeyboardInterrupt:
        failure = ProviderError("interrupted", stop_batch=True)
        raw_output = ""
    latency_ms = round((time.perf_counter() - started) * 1000)
    steps, final_state = _replay(env, task["seed"], raw_output) if failure is None else ([], None)
    return {
        "run_id": f"{task['task_id']}_r{rollout_idx}",
        "task_id": task["task_id"],
        "seed": task["seed"],
        "rollout_idx": rollout_idx,
        "model": model,
        "temperature": temperature,
        "prompt": task["prompt"],
        "raw_output": raw_output,
        "steps": steps,
        "final_state": final_state,
        "error": str(failure) if failure is not None else None,
        "latency_ms": latency_ms,
        "created_at": created_at,
    }, failure


def _prepare_tasks(tasks: list[dict]) -> dict[str, GridEnvironment]:
    environments = {}
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Task input must be a nonempty JSON array")
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get("task_id"), str) or not task["task_id"]:
            raise ValueError("Every task must have a nonempty task_id")
        task_id = task["task_id"]
        if task_id in environments:
            raise ValueError(f"Duplicate task_id: {task_id}")
        prompt = task.get("prompt")
        if type(task.get("seed")) is not int or not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"Task {task_id} must have an integer seed and nonempty prompt")
        environments[task_id] = GridEnvironment(task)
    return environments


def _read_prior_runs(
    path: Path, tasks: list[dict], model: str, temperature: float,
) -> tuple[bytes, dict[str, int], dict[str, int]]:
    contents = path.read_bytes()
    task_by_id = {task["task_id"]: task for task in tasks}
    indices = dict.fromkeys(task_by_id, 0)
    completed = dict.fromkeys(task_by_id, 0)
    for number, line in enumerate(contents.splitlines(), 1):
        try:
            record = json.loads(line)
            task_id = record["task_id"]
            task = task_by_id[task_id]
            index = indices[task_id]
            if (
                record["run_id"] != f"{task_id}_r{index}"
                or record["rollout_idx"] != index
                or record["seed"] != task["seed"]
                or record["prompt"] != task["prompt"]
                or record["model"] != model
                or record["temperature"] != temperature
            ):
                raise ValueError("Mismatched run metadata")
            if record["error"] in (None, "completion_length", "incomplete_completion"):
                completed[task_id] += 1
            indices[task_id] += 1
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"Prior record at line {number} does not match the selected tasks or settings") from None
    return contents, indices, completed


def run_batch(
    tasks: list[dict],
    output: Path,
    request: Callable[[str], str],
    *,
    model: str,
    temperature: float,
    rollouts: int,
    retries: int,
    interval: float,
    resume_from: Path | None = None,
    max_retry_wait: float = MAX_RETRY_WAIT,
) -> int:
    """Run in rounds, optionally copying an earlier log and filling missing model responses."""
    environments = _prepare_tasks(tasks)
    previous = b""
    next_indices = dict.fromkeys(environments, 0)
    completed = dict.fromkeys(environments, 0)
    if resume_from is not None:
        previous, next_indices, completed = _read_prior_runs(resume_from, tasks, model, temperature)
    total_attempts = 0
    delay = 0.0
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as file:
        if previous:
            file.write(previous)
            if not previous.endswith(b"\n"):
                file.write(b"\n")
            file.flush()
        for round_index in range(rollouts):
            for task in tasks:
                task_id = task["task_id"]
                if round_index < completed[task_id]:
                    continue
                for attempt in range(retries + 1):
                    if delay:
                        time.sleep(delay)
                    record, failure = _record_attempt(
                        task, environments[task_id], next_indices[task_id], request, model, temperature
                    )
                    file.write((json.dumps(record, allow_nan=False) + "\n").encode("utf-8"))
                    file.flush()
                    total_attempts += 1
                    next_indices[task_id] += 1
                    delay = interval

                    if failure is None:
                        break
                    if failure.retryable and attempt < retries:
                        retry_delay = failure.retry_after
                        if retry_delay is None:
                            retry_delay = RATE_LIMIT_COOLDOWN if str(failure) == "http_429" else 2**attempt
                        if retry_delay > max_retry_wait:
                            raise RuntimeError(f"{failure}: Retry-After exceeds {max_retry_wait:g} seconds")
                        delay = max(delay, retry_delay)
                        continue
                    if failure.stop_batch:
                        raise RuntimeError(f"Batch stopped after {record['run_id']}: {failure}")
                    break
    return total_attempts


def main(args: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, default=Path("data/tasks.json"))
    parser.add_argument("--output", type=Path, default=Path("data/raw_runs.jsonl"), help="new output file")
    parser.add_argument("--resume-from", type=Path, help="copy a prior log and fill missing model responses")
    parser.add_argument("--task-limit", type=int, help="use only the first N tasks")
    parser.add_argument("--rollouts", type=int, default=5, help="scheduled rollouts per task (default: 5)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--max-completion-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=float, default=30.0, help="connect/read timeout in seconds")
    parser.add_argument("--retries", type=int, default=1, help="extra attempts for transient failures (0 to 5)")
    parser.add_argument("--max-retry-wait", type=float, default=MAX_RETRY_WAIT,
                        help="stop if the provider asks to wait longer than this many seconds (default: 60)")
    parser.add_argument("--interval", type=float, default=6.0, help="minimum wait in seconds between requests")
    options = parser.parse_args(args)

    if options.rollouts < 1 or (options.task_limit is not None and options.task_limit < 1):
        parser.error("--rollouts and --task-limit must be positive")
    if not 0 <= options.temperature <= 2 or options.max_completion_tokens < 1:
        parser.error("--temperature must be between 0 and 2 and --max-completion-tokens must be positive")
    if not isfinite(options.timeout) or options.timeout <= 0:
        parser.error("--timeout must be a finite positive number")
    if not 0 <= options.retries <= 5 or not isfinite(options.interval) or options.interval < 0:
        parser.error("--retries must be between 0 and 5 and --interval must be finite and nonnegative")
    if not isfinite(options.max_retry_wait) or options.max_retry_wait < 0:
        parser.error("--max-retry-wait must be finite and nonnegative")

    try:
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if not api_key:
            # Read just the API key without changing the process environment.
            # https://saurabh-kumar.com/python-dotenv/reference/#dotenv_values
            config = dotenv_values(DOTENV_PATH, interpolate=False, encoding="utf-8-sig")
            api_key = (config.get("GROQ_API_KEY") or "").strip()
        if not api_key:
            parser.error("Set GROQ_API_KEY in the project .env file or in the environment")

        tasks = json.loads(options.tasks.read_text(encoding="utf-8"))
        if not isinstance(tasks, list):
            raise ValueError("Task input must be a JSON array")
        with requests.Session() as session:
            request = partial(
                complete, session, api_key, model=options.model, temperature=options.temperature,
                max_completion_tokens=options.max_completion_tokens, timeout=options.timeout,
            )
            total = run_batch(
                tasks[:options.task_limit], options.output, lambda prompt: request(prompt=prompt),
                model=options.model, temperature=options.temperature, rollouts=options.rollouts,
                retries=options.retries, interval=options.interval, resume_from=options.resume_from,
                max_retry_wait=options.max_retry_wait,
            )
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Wrote {total} attempts to {options.output}")


if __name__ == "__main__":
    main()
