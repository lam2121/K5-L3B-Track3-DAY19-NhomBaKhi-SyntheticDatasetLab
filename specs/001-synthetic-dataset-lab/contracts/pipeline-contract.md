# Pipeline Interface Contract (`[US1]` <-> `[US2]`)

> **Purpose:** Decouples **Nguyễn Duy Hưng (`2A202604110`, `src/env_gen/`)** and **Nguyễn Văn Lâm (`2A202604115`, `src/verifier_pipeline/`)** so both work from Minute 10 to Minute 75 with **zero waiting**.

---

## 1. Frozen Handoff Files

| Artifact | Producer | Consumer | Format |
|---|---|---|---|
| `data/tasks.json` | Nguyễn Duy Hưng (`task_gen.py`) | Nguyễn Duy Hưng (`run_model.py`), Nguyễn Văn Lâm (`build_dataset.py`) | JSON list of `Task` objects |
| `data/raw_runs.jsonl` | Nguyễn Duy Hưng (`run_model.py`) | Nguyễn Văn Lâm (`build_dataset.py`) | UTF-8 JSONL of `RawRun` objects |
| `fixtures/sample_tasks.json` | Both (Phase 2) | Nguyễn Duy Hưng (pilot), Nguyễn Văn Lâm (unit/red-team tests) | 3–5 valid `Task` objects |
| `fixtures/mock_runs.jsonl` | Both / Nguyễn Văn Lâm (Phase 2) | Nguyễn Văn Lâm (`test_verifier.py`, `test_pipeline.py`) | Synthetic `PASS`, `FAIL`, and exploit `RawRun` lines |

---

## 2. Python Function Signature Contract

Nguyễn Văn Lâm's verifier MUST expose a pure function matching this exact signature so `build_dataset.py` and any external reviewer can invoke it cleanly:

```python
def verify(task: dict, run: dict) -> dict:
    """
    Args:
        task: One Task dict matching data-model.md.
        run:  One RawRun dict matching data-model.md.

    Returns:
        {
            "run_id": str,
            "task_id": str,
            "status": "PASS" | "FAIL",
            "reason": str,
            "verifier_version": str,
            "normalized_key": str,
        }
    """
```

---

## 3. Output Format & Parsing Contract (Anti-Exploit Rules for `grid_pathfinding_v1`)

1. **Prompt Output Delimiter (locked `NC-04`):**
   - Model prompt instructs the model to end with a single line formatted exactly as `ANSWER: ["U", "R", ...]` (a JSON array of valid actions from `["U", "D", "L", "R"]`).
   - Verifier extracts ONLY from `ANSWER:` — requiring **exactly one** `ANSWER:` occurrence (or rejecting multiple `ANSWER:` blocks to defeat multi-answer listing exploits).
   - Verifier MUST NOT scan raw text for individual direction letters or rely on `run["final_state"]`.
2. **Error / Timeout / Empty Guard:**
   - If `run.get("error")` is not `None`, or `not run.get("raw_output", "").strip()`, `verify()` MUST immediately return `status="FAIL"` with explicit `reason="runtime_error"` or `"empty_output"`.
3. **Oversized Output Guard:**
   - Responses exceeding `12,000` chars or action lists longer than `max_steps` MUST return `FAIL` (`reason="oversized_output"` or `"exceeded_max_steps"`), preventing brute-force spam or step-budget bypass.
4. **Full Trajectory Replay Rules (Mandatory Checks):**
   - Every action MUST be in `{"U", "D", "L", "R"}`.
   - Each step MUST stay inside `[0, rows) × [0, cols)` and MUST NOT land on `#` (`wall_collision`).
   - Every coordinate in `task["spec"]["checkpoints"]` MUST be visited before or upon reaching `goal` (`missed_checkpoint`).
   - Final position after executing the sequence MUST equal `task["spec"]["goal"]` (`goal_not_reached`).
   - Total moves MUST satisfy `1 <= len(actions) <= task["spec"]["max_steps"]` (unless `start == goal` and `checkpoints == []`, though generator forbids trivial `start == goal`).
   - No moves allowed after terminating or malformed extra non-string elements in JSON array.

---

## 4. Integration CLI Contract (`reproduce.py`)

Nguyễn Văn Lâm provides a single command in repository root:

```powershell
python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl
```

**Expected Behavior:**
1. Validates schema integrity of `tasks.json` and `raw_runs.jsonl` (warns/fails loudly if `task_id` missing).
2. Runs `verify()` on every line of `raw_runs.jsonl` -> writes `data/verified_runs.jsonl`.
3. Deduplicates `PASS` runs by `normalized_key` (per `task_id`) -> writes `data/dataset.jsonl`.
4. Exports `FAIL` runs with reasons -> writes `data/rejected_samples.jsonl`.
5. Computes exact counts -> writes `reports/metrics.json` and prints a summary table to stdout.
