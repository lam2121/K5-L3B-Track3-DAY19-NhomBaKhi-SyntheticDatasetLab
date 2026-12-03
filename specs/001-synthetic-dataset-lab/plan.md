# Implementation Plan: Lab 19 Synthetic Dataset Pipeline

- **Feature**: `001-synthetic-dataset-lab`
- **Spec**: [spec.md](spec.md)
- **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

---

## 1. Technical Context

- **Language & Runtime**: Python 3.12+ (standard library + `pytest`; `google-genai` / `requests` for free-tier API inference).
- **Model Execution**: Free-tier API (Gemini free tier / Groq / OpenRouter) generating action sequences (`200` calls total for `40 × 5`), executed deterministically through `env.reset(seed)` and `env.step(action)`.
- **Storage Format**: Plain UTF-8 JSON / JSONL for human readability, Git diffability, and offline re-grading.
- **Execution Constraint**: 105-minute session -> `grid_pathfinding_v1` tasks are 100% self-contained in `data/tasks.json` and solved optimally via BFS (`reference_solver.py`).

---

## 2. Constitution Check

| Article | Compliance Mechanism |
|---|---|
| **Art. I (Determinism & Honesty)** | `verifier.py` emits strict `PASS`/`FAIL` + `reason`; `metrics.py` computes counts directly from JSONL files with zero hardcoded numbers. |
| **Art. II (Adversarial First)** | `tests/test_verifier.py` encodes 6–8 exploit cases per guide checklist; `v1 -> v2` patch logged and re-run on full pool. |
| **Art. III (Solvability & Band)** | `reference_solver.py` validates 100% of seeds before model generation; 10-task pilot ensures $0 < p < 1$. |
| **Art. IV (Zero-Wait Boundary)** | `data/raw_runs.jsonl` is the immutable handoff boundary; `[US2]` builds and tests against `fixtures/mock_runs.jsonl` in parallel with `[US1]`. |
| **Art. V (Disjoint Ownership)** | Nguyễn Duy Hưng (`2A202604110`) writes only under `src/env_gen/`; Nguyễn Văn Lâm (`2A202604115`) writes only under `src/verifier_pipeline/` and `tests/`. Zero merge conflicts. |
| **Art. VI (Free & Reproducible)** | Single entry point `reproduce.py` re-runs verification, dedupe, and metrics from saved raw runs. |

---

## 3. Disjoint Repository Architecture (Zero Merge Conflict)

```text
K5-L3B-Track3-DAY19-NhomBaKhi-SyntheticDatasetLab/
├── .specify/
│   ├── feature.json
│   └── memory/constitution.md
├── specs/001-synthetic-dataset-lab/
│   ├── spec.md
│   ├── plan.md
│   ├── data-model.md
│   ├── tasks.md
│   └── contracts/
│       └── pipeline-contract.md
│
├── fixtures/                          # Created together in Phase 2 (min 5-10)
│   ├── sample_tasks.json              # 3-5 real sample tasks matching schema
│   └── mock_runs.jsonl                # Synthetic PASS/FAIL/exploit runs for [US2]
│
├── src/
│   ├── env_gen/                       # === OWNER: NGUYỄN DUY HƯNG - 2A202604110 ([US1]) ===
│   │   ├── __init__.py
│   │   ├── task_gen.py                # Deterministic seed -> tasks.json
│   │   ├── env.py                     # reset(seed), actions, step(action)
│   │   ├── reference_solver.py        # Verifies 100% seed solvability
│   │   └── run_model.py               # Pilot + batch inference -> raw_runs.jsonl
│   │
│   └── verifier_pipeline/             # === OWNER: NGUYỄN VĂN LÂM - 2A202604115 ([US2]) ===
│       ├── __init__.py
│       ├── verifier.py                # verify(task, run) -> VerifyResult
│       ├── build_dataset.py           # Grade + dedupe + split dataset/rejected
│       └── metrics.py                 # Reproducible pass rate & signal stats
│
├── tests/                             # === OWNER: NGUYỄN VĂN LÂM - 2A202604115 ([US2]) ===
│   ├── test_verifier.py               # Unit + red-team exploit suite (v1 -> v2)
│   └── test_pipeline.py               # End-to-end test on fixtures/mock_runs.jsonl
│
├── data/
│   ├── tasks.json                     # Output of Nguyễn Duy Hưng
│   ├── raw_runs.jsonl                 # Output of Nguyễn Duy Hưng (handoff artifact)
│   ├── verified_runs.jsonl            # Output of Nguyễn Văn Lâm (all graded runs)
│   ├── dataset.jsonl                  # Deliverable: kept PASS runs after dedupe
│   └── rejected_samples.jsonl         # Deliverable: FAIL samples + reasons
│
├── reports/
│   └── metrics.json                   # Exact reproducible counts for README
│
├── reproduce.py                       # 1-command re-grade + filter + stats
├── README.md                          # Deliverable: 1-page lab report (finalized in Phase 5)
└── TEAM.md                            # Deliverable: team & individual contributions
```

---

## 4. Parallel 105-Minute Timeline

```text
Minute  0 ── 10 : Phase 1 & 2 TOGETHER — Resolve NC-01..NC-04, freeze contracts/ & fixtures/
Minute 10 ── 75 : Phase 3 PARALLEL (0s waiting)
                  ├── Nguyễn Duy Hưng (2A202604110) [US1]: src/env_gen/* -> tasks.json + pilot + raw_runs.jsonl
                  └── Nguyễn Văn Lâm (2A202604115) [US2]: src/verifier_pipeline/* + tests/* (tested on fixtures/)
Minute 75 ── 90 : Phase 4 CONVERGENCE [US3]
                  └── Run reproduce.py on real raw_runs.jsonl -> 30-sample manual audit -> v3 patch if needed
Minute 90 ─ 105 : Phase 5 SUBMIT
                  └── Update README.md (1 page) + TEAM.md + final verify run + git push
```

### Git Branch Strategy (Optional but Recommended)
- `main`: holds Phase 1–2 `specs/` and `fixtures/` after minute 10.
- `feat/us1-env-runner` (Nguyễn Duy Hưng · `2A202604110`) -> touches only `src/env_gen/`, `data/tasks.json`, `data/raw_runs.jsonl`.
- `feat/us2-verifier-pipeline` (Nguyễn Văn Lâm · `2A202604115`) -> touches only `src/verifier_pipeline/`, `tests/`, `reproduce.py`.
- Merge both cleanly into `main` at minute 75 with **zero overlapping files**.
