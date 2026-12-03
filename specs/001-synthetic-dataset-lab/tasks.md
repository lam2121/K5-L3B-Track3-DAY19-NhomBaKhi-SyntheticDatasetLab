# Tasks: Lab 19 Synthetic Dataset Pipeline

**Input**: Design documents from `specs/001-synthetic-dataset-lab/`  
**Prerequisites**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [pipeline-contract.md](contracts/pipeline-contract.md), [constitution.md](../../.specify/memory/constitution.md)  
**Format**: `- [ ] [TaskID] [P?] [Story?] Description with exact file path`  
- `[P]` = Parallelizable (touches separate files, zero dependency on incomplete sibling tasks)  
- `[US1]` = **Nguyễn Duy Hưng (`2A202604110`)** (`src/env_gen/`), `[US2]` = **Nguyễn Văn Lâm (`2A202604115`)** (`src/verifier_pipeline/` & `tests/`), `[US3]` = Both

---

## Phase 1: Setup (Minutes 0–5 · Joint)

- [x] T001 Create project folders `src/env_gen/`, `src/verifier_pipeline/`, `tests/`, `fixtures/`, `data/`, `reports/`
- [x] T002 [P] Initialize package markers `src/env_gen/__init__.py` and `src/verifier_pipeline/__init__.py`
- [x] T003 [P] Fill group header (`TenNhom`, `L3B`, submission link, member names & MSSV) in `TEAM.md` *(Note: `Task nhóm chọn` will be added at T008 after NC-01 is resolved)*

---

## Phase 2: Foundational — Contract Lock (Minutes 5–10 · BLOCKING GATE)

> **Purpose**: Resolve `NC-01..NC-04` and freeze schemas + fixtures so Nguyễn Duy Hưng and Nguyễn Văn Lâm work 100% independently from Minute 10 to Minute 75.

- [x] T004 Resolve `NC-01..NC-04` (task domain, model/provider, `N × k` scale, strict output delimiter) in `specs/001-synthetic-dataset-lab/spec.md`
- [x] T005 Lock domain-specific `spec` and `ground_truth` payload fields in `specs/001-synthetic-dataset-lab/data-model.md` and `specs/001-synthetic-dataset-lab/contracts/pipeline-contract.md`
- [x] T006 Create 3–5 real sample tasks in `fixtures/sample_tasks.json`
- [x] T007 [P] Create synthetic test runs (valid PASS, wrong FAIL, and exploit cases) in `fixtures/mock_runs.jsonl`
- [x] T008 Commit Phase 1–2 contract on `main` and create parallel branches `feat/us1-env-runner` (Nguyễn Duy Hưng · `2A202604110`) and `feat/us2-verifier-pipeline` (Nguyễn Văn Lâm · `2A202604115`) *(completed & merged via PR #1)*

**Checkpoint**: Contract frozen. Nguyễn Duy Hưng and Nguyễn Văn Lâm split immediately with zero waiting.

---

## Phase 3A: User Story 1 — Environment, Solvability & Raw Generation (Minutes 10–75 · Nguyễn Duy Hưng · `2A202604110`)

**Owner**: Nguyễn Duy Hưng (`2A202604110`) | **Touches only**: `src/env_gen/`, `data/tasks.json`, `data/raw_runs.jsonl`  
**Independent Goal**: Generate verified-solvable tasks and collect raw model outputs/trajectories into `data/raw_runs.jsonl` without waiting for `verifier.py`.

- [x] T010 [P] [US1] Implement deterministic environment (`reset(seed)`, `actions`, `step(action)` or prompt builder) in `src/env_gen/env.py`
- [x] T011 [P] [US1] Implement `reference_solver.py` to prove every task seed is solvable in `src/env_gen/reference_solver.py`
- [x] T012 [US1] Implement batch task generator validating 100% solvability with `reference_solver.py` -> write `data/tasks.json` from `src/env_gen/task_gen.py`
- [x] T013 [US1] Implement model runner (Ollama / Colab / free-tier API client with temperature, retry, timeout, and raw logging) in `src/env_gen/run_model.py`
- [x] T014 [US1] Run pilot on 10 tasks × 2 rollouts (or `fixtures/sample_tasks.json`), inspect outputs to verify delimiter compliance and non-trivial difficulty ($0 < p < 1$), adjust prompt/seed parameters if needed
- [x] T015 [US1] Execute full batch rollout ($N \times k$ runs) saving every attempt verbatim to `data/raw_runs.jsonl`
- [x] T016 [P] [US1] Draft Environment & Model Configuration notes (model name, date/version, temperature, seed range, prompt template) for `README.md` and `TEAM.md`

**Checkpoint `[US1]`**: `data/tasks.json` and `data/raw_runs.jsonl` ready for one-command grading.

---

## Phase 3B: User Story 2 — Verifier, Red-Team & Dataset Pipeline (Minutes 10–75 · Nguyễn Văn Lâm · `2A202604115`)

**Owner**: Nguyễn Văn Lâm (`2A202604115`) | **Touches only**: `src/verifier_pipeline/`, `tests/`, `reproduce.py`, draft `README.md`  
**Independent Goal**: Build and adversarially harden `verifier.py`, plus full filtering/dedupe/metrics pipeline, validated end-to-end on `fixtures/` without waiting for live model runs.

- [x] T020 [P] [US2] Implement `verify(task, run) -> VerifyResult` (v1) adhering to `contracts/pipeline-contract.md` in `src/verifier_pipeline/verifier.py` *(implemented both `verify_v1` baseline and hardened `verify` v2 for red-team comparison)*
- [x] T021 [P] [US2] Write red-team exploit unit tests covering at least 6 traps (constant answer, empty/oversized output, multi-answer listing, correct final answer with invalid steps/constraints, side effects, timeout/exception, prompt leak) in `tests/test_verifier.py`
- [x] T022 [US2] Run `pytest tests/test_verifier.py`, log which exploit(s) bypassed `v1`, patch `src/verifier_pipeline/verifier.py` to `v2`, and assert 100% test pass *(also caught & fixed prose `'answer:'` false-positive during red-team run)*
- [x] T023 [P] [US2] Implement deduplication & dataset splitting (`data/verified_runs.jsonl`, `data/dataset.jsonl`, `data/rejected_samples.jsonl`) in `src/verifier_pipeline/build_dataset.py`
- [x] T024 [P] [US2] Implement exact metrics calculator (`total_runs`, `pass_count`, `pass_rate`, `kept_after_dedupe`, `tasks_all_pass`, `tasks_all_fail`, `tasks_mixed_signal`, `fail_reasons_breakdown`) in `src/verifier_pipeline/metrics.py`
- [x] T025 [US2] Implement single-command CLI runner `reproduce.py` in repo root
- [x] T026 [US2] Write end-to-end pipeline test against `fixtures/sample_tasks.json` + `fixtures/mock_runs.jsonl` in `tests/test_pipeline.py` and verify `pytest` passes
- [x] T027 [P] [US2] Prepare 1-page `README.md` skeleton with sections for Task/Env, Verifier Logic, Red-Team Findings (`v1 -> v2`), Metrics Table, Limitations, Reproducibility Command, and AI Assistant Disclosure

**Checkpoint `[US2]`**: `reproduce.py` and `pytest` pass cleanly on `fixtures/` and are ready to ingest real `data/raw_runs.jsonl`.

---

## Phase 4: Convergence & Honest Audit (`[US3]` · Minutes 75–90 · Both)

- [x] T030 Merge `feat/us1-env-runner` and `feat/us2-verifier-pipeline` into `main`
- [x] T031 Run `python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl` to produce real `data/dataset.jsonl`, `data/rejected_samples.jsonl`, and `reports/metrics.json`
- [x] T032 [P] Inspect all `0/k PASS` tasks from `reports/metrics.json` using `src/env_gen/reference_solver.py` to confirm failures are model errors rather than broken tasks
- [x] T033 [P] Manually audit 20–30 randomly sampled runs from `data/verified_runs.jsonl` and record exact human-vs-verifier agreement (e.g., `28/30`) plus any discrepancy notes *(audited 30 random runs `seed=19`, `17 PASS / 13 FAIL`: `30/30` agreement with `v3`)*
- [x] T034 If manual audit uncovers a real-run exploit, patch `src/verifier_pipeline/verifier.py` (`v3`), add regression test in `tests/test_verifier.py`, and re-run `python reproduce.py` over the entire raw pool *(enforced terminal-goal rule matching `env.py` & `reference_solver.py`)*

---

## Phase 5: Polish & Submission (Minutes 90–105 · Both)

- [x] T040 Finalize 1-page `README.md` with real counts from `reports/metrics.json`, 2–3 sample rejected examples + reasons, red-team exploit summary, manual audit score, honest limitations / unfinished items, reproducibility command, and AI coding assistant attribution (if used)
- [x] T041 [P] Nguyễn Duy Hưng (`2A202604110`) fills personal section `## NguyenDuyHung-2A202604110` in `TEAM.md` (files owned, env/task details, model config, commit/evidence)
- [x] T042 [P] Nguyễn Văn Lâm (`2A202604115`) fills personal section `## NguyenVanLam-2A202604115` in `TEAM.md` (verifier checks, exploit tested & patched, exact counts, reproduce command, commit/evidence)
- [x] T043 Run clean verification: `pytest` + `python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl` and confirm output matches numbers in `README.md` 100%
- [ ] T044 Commit all deliverables (`src/`, `tests/`, `data/`, `reports/`, `specs/`, `README.md`, `TEAM.md`) and push before `12:45–13:00`
