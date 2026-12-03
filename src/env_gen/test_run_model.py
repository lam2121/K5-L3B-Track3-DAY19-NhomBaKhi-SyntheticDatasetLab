import json
from datetime import datetime
from unittest.mock import Mock

import pytest

from . import run_model
from .groq_client import ProviderError
from .task_gen import generate_task


def answer(task):
    return 'Brief explanation.\nANSWER: ' + json.dumps(task["ground_truth"]["reference_solution"]) + '\n'


def read_runs(output):
    return [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]


def run(tasks, output, request, *, rollouts=1, retries=0, resume_from=None):
    resume = {"resume_from": resume_from} if resume_from is not None else {}
    return run_model.run_batch(
        tasks, output, request, model="openai/gpt-oss-20b", temperature=0.7,
        rollouts=rollouts, retries=retries, interval=0, **resume,
    )


def test_runner_records_each_retry_before_waiting_and_replays_the_answer(tmp_path, monkeypatch):
    task = generate_task(0)
    output = tmp_path / "raw.jsonl"
    raw = answer(task)
    request = Mock(side_effect=[ProviderError("http_429", retryable=True, retry_after=3), raw])

    def check_written_before_retry(seconds):
        assert seconds == 3
        assert [record["error"] for record in read_runs(output)] == ["http_429"]

    monkeypatch.setattr(run_model.time, "sleep", check_written_before_retry)
    assert run([task], output, request, retries=1) == 2

    failed, success = read_runs(output)
    assert [record["run_id"] for record in (failed, success)] == ["t_0001_r0", "t_0001_r1"]
    assert [record["rollout_idx"] for record in (failed, success)] == [0, 1]
    assert failed["steps"] == [] and failed["final_state"] is None
    assert failed["raw_output"] == ""
    assert success["error"] is None and success["raw_output"] == raw
    assert success["prompt"] == task["prompt"] and success["seed"] == task["seed"]
    assert success["model"] == "openai/gpt-oss-20b" and success["temperature"] == 0.7
    assert success["latency_ms"] >= 0
    assert datetime.fromisoformat(success["created_at"]).utcoffset().total_seconds() == 0
    assert [step["action"] for step in success["steps"]] == task["ground_truth"]["reference_solution"]
    assert success["final_state"]["terminated_reason"] == "reached_goal"
    assert all(call.args == (task["prompt"],) for call in request.call_args_list)


@pytest.mark.parametrize("raw", [
    "", 'ANSWER: ["R"]\nextra', 'ANSWER: ["R"]\nANSWER: ["D"]',
    'ANSWER: [1]', 'ANSWER: ["X"]', 'a' * 12_001 + '\nANSWER: ["R"]',
    'ANSWER: ' + '[' * 1_100 + ']' * 1_100,
])
def test_runner_preserves_malformed_model_text_for_independent_grading(tmp_path, raw):
    output = tmp_path / "raw.jsonl"

    run([generate_task(0)], output, Mock(return_value=raw))

    record, = read_runs(output)
    assert record["raw_output"] == raw
    assert record["error"] is None
    assert record["steps"] == [] and record["final_state"] is None


def test_batch_runs_in_rounds_and_preserves_partial_timeout_responses(tmp_path):
    tasks = [generate_task(0), generate_task(1)]
    output = tmp_path / "raw.jsonl"
    request = Mock(side_effect=[ProviderError("timeout", raw_output="partial"), "", "", ""])

    assert run(tasks, output, request, rollouts=2) == 4
    records = read_runs(output)
    assert [record["run_id"] for record in records] == ["t_0001_r0", "t_0002_r0", "t_0001_r1", "t_0002_r1"]
    assert records[0]["error"] == "timeout" and records[0]["raw_output"] == "partial"


def test_fatal_error_stops_after_recording_the_attempt(tmp_path):
    output = tmp_path / "raw.jsonl"
    request = Mock(side_effect=ProviderError("http_401", stop_batch=True))

    with pytest.raises(RuntimeError, match="http_401"):
        run([generate_task(0)], output, request, rollouts=2, retries=1)

    assert request.call_count == 1
    assert [record["error"] for record in read_runs(output)] == ["http_401"]


def test_rate_limit_longer_than_retry_budget_stops_with_record(tmp_path):
    output = tmp_path / "raw.jsonl"
    request = Mock(side_effect=ProviderError("http_429", retryable=True, retry_after=90))

    with pytest.raises(RuntimeError, match="Retry-After"):
        run([generate_task(0)], output, request, rollouts=2, retries=1)

    assert request.call_count == 1
    assert [record["error"] for record in read_runs(output)] == ["http_429"]


def test_runner_can_wait_through_longer_provider_cooldown(tmp_path, monkeypatch):
    task = generate_task(0)
    request = Mock(side_effect=[ProviderError("http_429", retryable=True, retry_after=173), answer(task)])
    sleep = Mock()
    monkeypatch.setattr(run_model.time, "sleep", sleep)

    assert run_model.run_batch(
        [task], tmp_path / "raw.jsonl", request, model="openai/gpt-oss-20b", temperature=0.7,
        rollouts=1, retries=1, interval=0, max_retry_wait=300,
    ) == 2
    sleep.assert_called_once_with(173)


def test_resume_preserves_old_attempts_and_calls_only_missing_rollouts(tmp_path):
    tasks = [generate_task(0), generate_task(1)]
    original = tmp_path / "partial.jsonl"
    resumed = tmp_path / "resumed.jsonl"
    limited = ProviderError("http_429", retryable=True, stop_batch=True)
    first_request = Mock(side_effect=[answer(tasks[0]), limited])
    with pytest.raises(RuntimeError, match="http_429"):
        run(tasks, original, first_request)
    original_bytes = original.read_bytes()

    request = Mock(return_value=answer(tasks[1]))
    assert run(tasks, resumed, request, resume_from=original) == 1

    request.assert_called_once_with(tasks[1]["prompt"])
    assert original.read_bytes() == original_bytes
    assert resumed.read_bytes().startswith(original_bytes)
    assert [record["run_id"] for record in read_runs(resumed)] == ["t_0001_r0", "t_0002_r0", "t_0002_r1"]


def test_resume_rejects_a_changed_task_before_calling_the_api(tmp_path):
    task = generate_task(0)
    original = tmp_path / "original.jsonl"
    output = tmp_path / "resumed.jsonl"
    run([task], original, Mock(return_value=answer(task)))
    request = Mock()

    with pytest.raises(ValueError, match="match"):
        run([dict(task, prompt="different")], output, request, resume_from=original)

    request.assert_not_called()
    assert not output.exists()


def test_rate_limit_without_retry_after_uses_a_cooldown(tmp_path, monkeypatch):
    task = generate_task(0)
    output = tmp_path / "raw.jsonl"
    request = Mock(side_effect=[ProviderError("http_429", retryable=True), answer(task)])
    sleep = Mock()
    monkeypatch.setattr(run_model.time, "sleep", sleep)

    assert run([task], output, request, retries=1) == 2

    sleep.assert_called_once_with(10)


def test_trace_stops_at_termination_and_preserves_following_actions_in_raw_text(tmp_path):
    task = generate_task(0)
    output = tmp_path / "raw.jsonl"
    route = task["ground_truth"]["reference_solution"]
    raw = "ANSWER: " + json.dumps(route + ["U"])

    run([task], output, Mock(return_value=raw))

    record, = read_runs(output)
    assert [step["action"] for step in record["steps"]] == route
    assert record["raw_output"] == raw


def test_cancellation_during_request_is_logged_before_exit(tmp_path):
    output = tmp_path / "raw.jsonl"
    request = Mock(side_effect=KeyboardInterrupt)

    with pytest.raises(RuntimeError, match="interrupted"):
        run([generate_task(0)], output, request, rollouts=2)

    assert request.call_count == 1
    assert [record["error"] for record in read_runs(output)] == ["interrupted"]


def test_existing_output_is_not_overwritten_or_used_for_requests(tmp_path):
    output = tmp_path / "raw.jsonl"
    output.write_text("existing file", encoding="utf-8")
    request = Mock()

    with pytest.raises(FileExistsError):
        run([generate_task(0)], output, request)

    request.assert_not_called()
    assert output.read_text(encoding="utf-8") == "existing file"


def test_cli_selects_tasks_and_requires_an_api_key(tmp_path, monkeypatch):
    tasks = [generate_task(0), generate_task(1)]
    task_path, output = tmp_path / "tasks.json", tmp_path / "raw.jsonl"
    task_path.write_text(json.dumps(tasks), encoding="utf-8")
    args = ["--tasks", str(task_path), "--output", str(output), "--task-limit", "1", "--rollouts", "1"]
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(run_model, "DOTENV_PATH", tmp_path / ".env", raising=False)

    with pytest.raises(SystemExit) as failure:
        run_model.main(args)
    assert failure.value.code == 2
    assert not output.exists()

    request = Mock(return_value=answer(tasks[0]))
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(run_model, "complete", request)
    run_model.main(args)
    assert request.call_args.args[1] == "test-key"
    assert request.call_args.kwargs["prompt"] == tasks[0]["prompt"]
    assert [record["task_id"] for record in read_runs(output)] == [tasks[0]["task_id"]]


@pytest.mark.parametrize("process_key", [None, "key-from-process"])
def test_cli_uses_dotenv_as_fallback_without_loading_other_variables(tmp_path, monkeypatch, process_key):
    task = generate_task(0)
    task_path, output = tmp_path / "tasks.json", tmp_path / "raw.jsonl"
    task_path.write_text(json.dumps([task]), encoding="utf-8")
    env_path = tmp_path / ".env"
    env_path.write_text('GROQ_API_KEY="key-from-file"\nLAB_UNRELATED=example\n', encoding="utf-8-sig")
    monkeypatch.setattr(run_model, "DOTENV_PATH", env_path, raising=False)
    monkeypatch.delenv("LAB_UNRELATED", raising=False)
    if process_key is None:
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GROQ_API_KEY", process_key)
    request = Mock(return_value=answer(task))
    monkeypatch.setattr(run_model, "complete", request)

    run_model.main(["--tasks", str(task_path), "--output", str(output), "--rollouts", "1"])

    assert request.call_args.args[1] == (process_key or "key-from-file")
    assert "LAB_UNRELATED" not in run_model.os.environ
    assert "key-from-file" not in output.read_text(encoding="utf-8")
