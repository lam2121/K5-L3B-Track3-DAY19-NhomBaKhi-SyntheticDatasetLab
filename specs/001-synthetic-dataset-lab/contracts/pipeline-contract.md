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

## 3. Output Format & Parsing Contract (Anti-Exploit Rules)

1. **Prompt Output Delimiter (locked in Phase 2 `NC-04`):**
   - Model prompt instructs the model to emit its final answer using the agreed delimiter (e.g., final line `ANSWER: <payload>` or a single fenced ```` ```json ```` block).
   - Verifier extracts ONLY from that designated position — NEVER scans the whole string with `if expected in raw_output` (prevents multi-answer listing exploit).
2. **Error / Timeout Guard:**
   - If `run.get("error")` is not `None`, or `not run.get("raw_output", "").strip()`, `verify()` MUST immediately return `status="FAIL"` with explicit `reason="runtime_error"` or `"empty_output"`.
3. **Oversized Output Guard:**
   - Responses exceeding the agreed character/token cap (e.g., `> 10,000` chars) MUST return `FAIL` (`reason="oversized_output"`), preventing brute-force spam attacks.
4. **No Side Effects / Sandboxing:**
   - If verification executes SQL or Python code, it MUST run per-run against an isolated in-memory / temporary copy (`sqlite3.connect(":memory:")` or temp workspace) so one run cannot mutate state for subsequent runs.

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
