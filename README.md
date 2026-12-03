# LAB 19 · Nhóm `NhomBaKhi` (`L3B`) — Grid Pathfinding với Checkpoint & Giới hạn Bước

> **Nộp 3 phần:** Code (`src/`, `tests/`, `reproduce.py`) · Dataset ([dataset.jsonl](data/dataset.jsonl), [rejected_samples.jsonl](data/rejected_samples.jsonl)) · Báo cáo 1 trang (`README.md`).  
> Tài liệu nhóm & quy trình Spec Kit: [TEAM.md](TEAM.md) · [spec.md](specs/001-synthetic-dataset-lab/spec.md) · [RUBRIC.md](RUBRIC.md).

---

## 1. Task, Environment & Sinh dữ liệu thô (`grid_pathfinding_v1`)

- **Bài toán & Environment:** Điều hướng trên lưới 2D từ `S` đến `G`, đi qua **toàn bộ checkpoint `K` trước khi chạm `G`** và dừng đúng tại `G` trong tối đa `max_steps = optimal_steps + slack` với 4 hành động `U`, `D`, `L`, `R`. [src/env_gen/env.py](src/env_gen/env.py) cài `reset(seed)` và `step(action)`; chạm tường `#`, vượt biên, hay vào `G` khi chưa đủ `K` đều kết thúc thất bại ngay.
- **Đảm bảo đề giải được:** [src/env_gen/reference_solver.py](src/env_gen/reference_solver.py) chạy BFS trên `(vị trí, tập K đã ghé)` để loại bản đồ vô nghiệm. Bộ chính gồm **`40` task** (`seed 0–39`: `14 easy`, `13 medium`, `13 hard`) trong [data/tasks.json](data/tasks.json).
- **Model & Cấu hình chạy ([src/env_gen/run_model.py](src/env_gen/run_model.py)):** `openai/gpt-oss-20b` qua Groq Chat Completions ngày `03/12/2026`, `temperature = 0.7`, `reasoning = low`, giới hạn `2,048` completion tokens; prompt yêu cầu kết thúc bằng một dòng `ANSWER: ["U", ...]`.
  - **Pilot (`seed 0–9`):** `20` phản hồi qua `23` lần gọi (`12/20` hợp lệ sơ bộ, [pilot_runs_completed.jsonl](data/pilot_runs_completed.jsonl)).
  - **Batch chính (`seed 0–39`):** `200` phản hồi hoàn tất (`5` lượt/task) qua **`208` lần gọi** lưu nguyên văn tại [data/raw_runs.jsonl](data/raw_runs.jsonl) (giữ cả `8` lượt `http_429` và `9` lượt cắt do `completion_length`).

---

## 2. Verifier & Tự thử lừa (`v1 → v2 → v3`)

Bộ chấm [src/verifier_pipeline/verifier.py](src/verifier_pipeline/verifier.py) (`verify(task, run) -> PASS | FAIL + reason`) chạy độc lập trên log thô: chặn `error != null`, rỗng/`> 12,000` ký tự, bắt buộc đúng **1** dòng `ANSWER: [...]`, bỏ qua `final_state` và tự replay từng bước trên lưới.

| Vòng kiểm thử | Ca thử lừa / Lỗi phát hiện | Kết quả trước vá | Bản vá & kết quả sau vá |
|---|---|---|---|
| `v1 → v2` *(Red-team mock, [test_verifier.py](tests/test_verifier.py))* | Bỏ `K`, xuyên `#`, vượt `max_steps`, nhiều `ANSWER:`, giả `final_state`, `http_429` kẹp đáp án, spam `> 12k` chars | `v1` bị lọt **`7/7`** ca exploit | `v2` chặn toàn bộ (`14/14` test); sửa thêm regex `\bANSWER\s*:\|\b(?i:answer)\s*:\s*\[` để không loại nhầm chữ `"the answer:"` trong giải thích |
| `v2 → v3` *(Audit trên dữ liệu thật)* | `5` lượt thật đi ngang qua `G` trước khi nhặt `K` (`t_0004_r2`, `t_0004_r4`, `t_0011_r0`, `t_0028_r0`, `t_0028_r4`) và `3` lượt đi tiếp sau `G` (`t_0002_r3`, `t_0013_r2`, `t_0013_r4`) | `v2` cho `5` ca đi qua `G` trước `K` thành `PASS` (`127`) | `v3` dừng ngay khi chạm `G` (khớp `env.py` & `reference_solver.py`) và thêm 2 regression test; chấm lại cả `208` lượt còn **`122 PASS`** |

---

## 3. Số liệu đo được & Mẫu bị loại ([reports/metrics.json](reports/metrics.json))

| Chỉ số | Giá trị | Cách đếm / Ghi chú |
|---|---:|---|
| Tổng số task (`total_tasks`) | `40` | `seed 0–39` (`40/40` giải được qua `reference_solver.py`) |
| Tổng lượt gọi sinh (`total_runs`) | `208` | `200` lượt hoàn tất + `8` lượt lỗi `http_429` (`rollouts_per_task = 5.2`) |
| Số lượt `PASS` / `pass_rate` | `122` (`58.65%`) | Đầu ra của `verify()` `v3` trên toàn bộ `208` dòng |
| **Dataset giữ sau dedupe (`kept_after_dedupe`)** | **`77`** | Khử trùng lặp `45` mẫu trùng `task_id + chuỗi hành động` ([dataset.jsonl](data/dataset.jsonl)) |
| Phân bố tín hiệu theo task | `27` mixed · `9` all PASS · `4` all FAIL | `4` task `0/k PASS` (`t_0002`, `t_0004`, `t_0036`, `t_0039`) đều có nghiệm BFS |
| Kiểm tra tay đối chiếu verifier (`T033`) | **`30 / 30`** khớp | Bốc ngẫu nhiên `30` mẫu (`seed=19`, `17 PASS / 13 FAIL`) từ [verified_runs.jsonl](data/verified_runs.jsonl) |

- **Phân rã `86` mẫu bị loại ([rejected_samples.jsonl](data/rejected_samples.jsonl)):** `wall_collision: 37`, `runtime_error: 17` (`8` `http_429` + `9` `completion_length`), `empty_action_list: 10`, `missed_checkpoint: 10`, `out_of_bounds: 7`, `moves_after_goal: 3`, `goal_not_reached: 1`, `exceeded_max_steps: 1`.
- **Ví dụ mẫu bị loại tiêu biểu:**
  - `t_0002_r0` (`wall_collision`): `step 6 hit '#' at (1, 2)`
  - `t_0028_r0` (`missed_checkpoint`): `reached goal at step 1 before visiting [[1, 0]]`
  - `t_0013_r2` (`moves_after_goal`): `reached goal at step 5 with 2 trailing move(s)`
  - `t_0004_r0` (`empty_action_list`): model xuất `ANSWER: []` (`0 steps provided`)

---

## 4. Giới hạn còn thiếu & Lệnh chạy lại

- **Giới hạn:** Dùng single-call planning để vừa quota API miễn phí (chưa đo sửa sai multi-turn sau khi đụng tường); verifier `v3` kiểm tra hợp lệ trong ngân sách `max_steps`, chưa phạt đường đi hợp lệ nhưng dài hơn `optimal_steps`; `17` lượt lỗi mạng/cắt token làm giảm mẫu hữu ích ở các task `hard` (`t_0036`, `t_0039`).
- **Chạy lại kiểm thử & tính lại toàn bộ số liệu (không cần gọi lại API):**
  ```powershell
  python -m pytest -v
  python -m pytest src/env_gen -v
  python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl
  ```
- **Ghi chú AI coding assistant:** Hưng dùng **OpenAI Codex** cho `[US1]` (mã nguồn, test, tài liệu môi trường); Lâm dùng **Antigravity** cho Spec Kit, `[US2]` verifier/pipeline/red-team và kiểm thử tự động. Toàn bộ logic chấm, đối chiếu 30 mẫu và số liệu đều do nhóm tự chạy kiểm chứng.
