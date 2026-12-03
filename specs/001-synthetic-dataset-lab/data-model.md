# Data Model: Lab 19 Synthetic Dataset Pipeline

- **Feature**: `001-synthetic-dataset-lab`
- **Status**: Frozen once Phase 2 completes (Minute 10)

---

## 1. `Task` (`data/tasks.json` — array of objects)

Produced by **Nguyễn Duy Hưng (`2A202604110`)** (`src/env_gen/task_gen.py`). Read by **Nguyễn Duy Hưng** (`run_model.py`) and **Nguyễn Văn Lâm** (`verifier.py`).

```json
{
  "task_id": "t_0001",
  "seed": 0,
  "difficulty": "medium",
  "prompt": "Full prompt text presented to the model (MUST NOT leak answer).",
  "spec": {
    "domain": "<NC-01 domain name>",
    "constraints_or_inputs": {}
  },
  "ground_truth": {
    "expected": null,
    "reference_solution": "<verified valid solution from reference_solver.py>"
  }
}
```

### Rules
- `task_id` MUST be unique across `data/tasks.json`.
- `seed` MUST deterministically reproduce the exact same `Task`.
- `prompt` MUST NOT contain `ground_truth.expected` or `ground_truth.reference_solution`.

---

## 2. `RawRun` (`data/raw_runs.jsonl` — 1 JSON object per line)

Produced by **Nguyễn Duy Hưng (`2A202604110`)** (`src/env_gen/run_model.py`). Read by **Nguyễn Văn Lâm (`2A202604115`)** (`build_dataset.py`).

```json
{
  "run_id": "t_0001_r0",
  "task_id": "t_0001",
  "seed": 0,
  "rollout_idx": 0,
  "model": "qwen3:1.7b",
  "temperature": 0.7,
  "prompt": "Exact prompt sent to model",
  "raw_output": "Full raw response text from model",
  "steps": [],
  "final_state": null,
  "error": null,
  "latency_ms": 842
}
```

### Rules
- Every attempted rollout MUST write one line, even if `error` is non-null (timeout, API error, malformed output).
- `steps` and `final_state` hold multi-turn action trajectories if the chosen domain is multi-turn; empty `[]` / `null` if single-turn.

---

## 3. `VerifyResult` (attached in `data/verified_runs.jsonl`)

Produced by **Nguyễn Văn Lâm (`2A202604115`)** (`src/verifier_pipeline/verifier.py`).

```json
{
  "run_id": "t_0001_r0",
  "task_id": "t_0001",
  "status": "PASS",
  "reason": "All 4 constraints satisfied; parsed answer matched expected.",
  "verifier_version": "v2",
  "normalized_key": "canonical hash/string used for deduplication"
}
```

### Rules
- `status` MUST be strictly `"PASS"` or `"FAIL"`.
- `reason` MUST be non-empty on every run (especially `"FAIL"` so `rejected_samples.jsonl` explains why).
- If `RawRun.error` is non-null or `raw_output` is empty, `status` MUST be `"FAIL"`.

---

## 4. `DatasetRecord` (`data/dataset.jsonl`) & `RejectedSample` (`data/rejected_samples.jsonl`)

Produced by **Nguyễn Văn Lâm (`2A202604115`)** (`src/verifier_pipeline/build_dataset.py`).

- **`data/dataset.jsonl`**: Deduplicated `PASS` runs containing `{run_id, task_id, prompt, raw_output, steps, extracted_answer, model, verifier_version}`.
- **`data/rejected_samples.jsonl`**: `FAIL` runs (or representative sample subset + summary) containing `{run_id, task_id, prompt, raw_output, status: "FAIL", reason, verifier_version}`.

---

## 5. `DatasetMetrics` (`reports/metrics.json`)

Produced by **Nguyễn Văn Lâm (`2A202604115`)** (`src/verifier_pipeline/metrics.py`). Directly feeds `README.md`.

```json
{
  "verifier_version": "v2",
  "model": "qwen3:1.7b",
  "temperature": 0.7,
  "total_tasks": 50,
  "rollouts_per_task": 4,
  "total_runs": 200,
  "error_runs": 3,
  "pass_count": 78,
  "fail_count": 122,
  "pass_rate": 0.39,
  "kept_after_dedupe": 61,
  "tasks_at_least_one_pass": 34,
  "tasks_all_pass": 6,
  "tasks_all_fail": 16,
  "tasks_mixed_signal": 28,
  "fail_reasons_breakdown": {
    "wrong_answer": 74,
    "invalid_format": 31,
    "constraint_violation": 14,
    "runtime_error": 3
  }
}
```
