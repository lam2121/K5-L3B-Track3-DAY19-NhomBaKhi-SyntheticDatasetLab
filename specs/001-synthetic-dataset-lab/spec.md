# Feature Specification: Lab 19 Synthetic Dataset Pipeline

- **Feature ID**: `001-synthetic-dataset-lab`
- **Status**: `Locked — Ready for Phase 3 Parallel Execution`
- **Timebox**: `105 minutes` (submit `12:45–13:00`)
- **Team Split**: 2 independent engineers (`Nguyễn Duy Hưng - 2A202604110` = `[US1]`, `Nguyễn Văn Lâm - 2A202604115` = `[US2]`, Converge = `[US3]`)

---

## Resolved Specifications (Locked in Phase 2)

- **NC-01 — Chosen Task Domain**: **Grid Pathfinding with Mandatory Checkpoints & Step Budget (`grid_pathfinding_v1`)**. Each task is a deterministic `rows × cols` ASCII grid (`S` = start, `G` = goal, `#` = wall, `K` = mandatory checkpoints/keys, `.` = open cell) with allowed actions `["U", "D", "L", "R"]` and strict `max_steps` budget (`optimal_steps + slack`).
- **NC-02 — Model & Free Runtime**: **Free-tier LLM API** (Gemini free tier via `google-genai` or Groq / OpenRouter via `requests`; exact model ID, date, and temperature logged per run in `data/raw_runs.jsonl` and `README.md`). One inference call generates an action trajectory, which `env.py` executes step-by-step via `reset(seed)` and `step(action)`.
- **NC-03 — Target Rollout Scale**: **`40` tasks × `5` rollouts = `200` total runs** (preceded by a 10-task × 2-rollout calibration pilot).
- **NC-04 — Strict Output Delimiter**: Model MUST conclude its response with a single JSON action array prefixed by `ANSWER:`, e.g. `ANSWER: ["R", "D", "R"]` (no multiple `ANSWER:` lines). Verifier parses ONLY the final `ANSWER:` JSON array and rejects multi-answer listing or trailing garbage.

---

## User Stories & Acceptance Scenarios

### `[US1]` Task Environment, Solvability Check & Raw Rollout Generation *(Owner: Nguyễn Duy Hưng · 2A202604110)*

**Goal:** Build a deterministic environment and task generator, verify every seed is solvable, calibrate difficulty via a small pilot, and generate raw model rollouts without waiting for the final verifier.

**Acceptance Scenarios:**
1. **Given** a range of integer seeds `0..N-1`, **When** `task_gen.py` generates `data/tasks.json`, **Then** every task matches `data-model.md` (`Task` schema) and reproduces identically on re-run with the same seed.
2. **Given** `data/tasks.json`, **When** `reference_solver.py` executes against all generated tasks, **Then** 100% of tasks are proven solvable (or unsolvable seeds are filtered/regenerated before model inference).
3. **Given** a 10-task × 2-rollout pilot, **When** Nguyễn Duy Hưng inspects outputs and timing, **Then** task difficulty / temperature is adjusted so outputs follow the agreed delimiter and avoid trivial `0%` or `100%` pass collapse.
4. **Given** the calibrated task suite, **When** `run_model.py` runs `N × k` rollouts, **Then** every attempt (including errors/timeouts) is persisted verbatim to `data/raw_runs.jsonl` matching the frozen `RawRun` contract.

---

### `[US2]` Deterministic Verifier, Red-Team Audit & Dataset Filtering *(Owner: Nguyễn Văn Lâm · 2A202604115)*

**Goal:** Build an objective code verifier, red-team it against adversarial/lazy model outputs, and implement a reproducible filtering, deduplication, and metrics pipeline tested against mock fixtures without waiting for live model inference.

**Acceptance Scenarios:**
1. **Given** `fixtures/sample_tasks.json` and `fixtures/mock_runs.jsonl`, **When** `verifier.py` grades each run, **Then** it outputs `PASS` or `FAIL` with a deterministic machine-readable `reason`, and any crash/timeout/empty output always returns `FAIL`.
2. **Given** an adversarial red-team test suite (`tests/test_verifier.py`) covering at least 6 exploit patterns (constant/common output, empty or oversized output, multiple-answer listing, correct final answer with invalid steps/constraints, side effects/prompt injection, answer leaked in prompt), **When** `pytest` runs, **Then** all known exploits that bypassed `v1` are caught and blocked by `v2` (and documented for `README.md`).
3. **Given** `data/tasks.json` + `data/raw_runs.jsonl` (or mock equivalents during Phase 3), **When** `build_dataset.py` executes, **Then** it outputs `data/dataset.jsonl` (deduplicated `PASS` samples), `data/rejected_samples.jsonl` (representative `FAIL` samples with reasons), and `reports/metrics.json` with exact tier counts (`total_runs`, `pass_count`, `after_dedupe`, `tasks_all_pass`, `tasks_all_fail`, `tasks_mixed_signal`).

---

### `[US3]` Zero-Friction Convergence, Manual Audit & Final Submission *(Owner: Both)*

**Goal:** Merge both tracks via one integration run, audit verifier alignment against human judgment on real runs, and deliver honest, reproducible documentation.

**Acceptance Scenarios:**
1. **Given** real `data/tasks.json` and `data/raw_runs.jsonl` from `[US1]` and `build_dataset.py` from `[US2]`, **When** executed with one command (`python reproduce.py`), **Then** all final dataset files and metrics regenerate deterministically without manual edits.
2. **Given** 20–30 randomly sampled real trajectories from `data/raw_runs.jsonl`, **When** both members manually inspect and grade them, **Then** agreement rate with `verifier.py` (e.g., `28/30`) and any discrepancies are recorded truthfully in `README.md`.
3. **Given** any task with `0/k` passes, **When** cross-checked against `reference_solver.py`, **Then** the team confirms and documents whether failures stem from model capability or task defects.
4. **Given** final artifacts (`Code`, `Dataset`, 1-page `README.md`, `TEAM.md`), **When** reviewed against `RUBRIC.md`, **Then** verifier logic, exploit tests + patch, reproducible metrics, limitations, and AI coding assistant attribution (if used) are complete.

---

## Functional Requirements

- **FR-001:** Environment and task generation MUST be deterministic by `seed` (`reset(seed)`).
- **FR-002:** Every task MUST include or pass a `reference_solution` check before dataset generation.
- **FR-003:** Verifier MUST return structured `{status: "PASS" | "FAIL", reason: str, verifier_version: str}` and MUST NOT rely on LLM-as-a-judge.
- **FR-004:** Red-team suite MUST include at least one documented exploit test against `v1` and verification of its patch in `v2` (or documented proof of attempted exploits if none bypassed).
- **FR-005:** Raw model runs MUST be preserved intact (`data/raw_runs.jsonl`) so verifier upgrades (`v1 -> v2 -> v3`) can re-grade the full pool without re-calling the model.
- **FR-006:** Deduplication MUST normalize outputs/trajectories before counting `kept_after_dedupe` in `reports/metrics.json`.
- **FR-007:** `README.md` MUST stay concise (~1 page) and report exact counts, model/runtime config, seed range, red-team exploit findings, manual audit score, known limitations, and reproducibility command.
- **FR-008:** `TEAM.md` MUST contain group metadata, member table, and individual `## HoVaTen-MSSV` sections with exact file paths / commit hashes / evidence.
