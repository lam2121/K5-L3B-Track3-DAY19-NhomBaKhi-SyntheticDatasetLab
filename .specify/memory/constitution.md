# Project Constitution · Lab 19 Synthetic Dataset Lab

> Governance rules for `K5-L3B-Track3-DAY19-NhomBaKhi-SyntheticDatasetLab`.
> Every feature specification, implementation plan, and task MUST comply with these articles.

## Article I — Machine-Verifiable Grading & Honesty
1. Every sample MUST be graded deterministically by code (`verify(task, run) -> PASS | FAIL` with a clear `reason`), never by subjective human feel.
2. Metrics MUST be reported honestly with exact denominator, configuration, and reproducible command. Fabricating numbers or hiding broken runs violates the rubric ([RUBRIC.md](../../RUBRIC.md)).
3. Any component that fails to run or finishes partially MUST be documented accurately in `README.md` and `TEAM.md`.

## Article II — Adversarial Verification Before Trusting Counts
1. Before finalizing dataset statistics, the verifier MUST undergo red-team testing as a "lazy/adversarial model" (constant answers, empty/oversized output, multiple-answer listing, right answer with invalid intermediate steps/constraints, side effects, prompt leakage, and timeout/exception handling).
2. Any exploit discovered MUST be recorded (what bypassed `v1`, how `v2` patched it) and the entire raw pool MUST be re-graded after patching.
3. Exceptions, crashes, or timeouts MUST always map to `FAIL`, never `PASS`.

## Article III — Guaranteed Solvability & Intermediate Difficulty
1. Every generated task seed MUST pass a deterministic `reference_solver` (or ground-truth validity check) before inclusion, preventing unsolvable tasks (e.g., Water Jugs Seed 3 trap).
2. Task difficulty and model selection SHOULD target intermediate pass rates ($0 < p < 1$) so the verifier differentiates outcomes ($1 - p^k - (1-p)^k$).

## Article IV — Zero-Wait Architecture via Raw Persistence
1. **Decoupling boundary:** Model rollout outputs MUST be saved verbatim to `data/raw_runs.jsonl` before grading or filtering.
2. Generation (`[US1]`) and Verification/Filtering (`[US2]`) MUST communicate exclusively through the frozen schema in `specs/001-synthetic-dataset-lab/contracts/pipeline-contract.md`.
3. Neither teammate may require live completion of the other's implementation during Phase 3 (`Phút 10–75`); verification and filtering MUST be developed and tested against `fixtures/` independently.

## Article V — Disjoint Code Ownership
1. **Nguyễn Duy Hưng — `2A202604110` (`[US1]`)** owns `src/env_gen/` and raw artifacts (`data/tasks.json`, `data/raw_runs.jsonl`).
2. **Nguyễn Văn Lâm — `2A202604115` (`[US2]`)** owns `src/verifier_pipeline/`, `tests/`, and processed outputs (`data/dataset.jsonl`, `data/rejected_samples.jsonl`, `reports/metrics.json`).
3. Both share ownership of `specs/001-synthetic-dataset-lab/` (frozen after Phase 2) and converge in Phase 4–5 on `README.md` and `TEAM.md`.

## Article VI — Free Compute, Small Footprint & AI Attribution
1. Only free/open tools may be used (Python stdlib, SQLite, `pytest`, local open models like Ollama/llama.cpp/MLX, free Colab/Kaggle, or free-tier APIs).
2. Re-running verification, filtering, and statistics from `data/raw_runs.jsonl` MUST work via a single documented command.
3. If an AI coding assistant is used by either member, one attribution line MUST be recorded in both `README.md` and that member's section in `TEAM.md`.
