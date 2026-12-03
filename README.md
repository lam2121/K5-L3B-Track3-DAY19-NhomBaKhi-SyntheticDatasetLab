# LAB 19 · Nhóm `NhomBaKhi` (`L3B`) — Grid Pathfinding với Checkpoint & Giới hạn Bước

> **Tình trạng:** Đã hoàn thiện phần **Verifier, Red-team & Pipeline lọc/thống kê (`[US2]`)** và kiểm thử trên `fixtures/`. Đang chờ dữ liệu thật từ `[US1]` (`data/tasks.json`, `data/raw_runs.jsonl`) để chạy `reproduce.py` và chốt số liệu thực tế.  
> Tài liệu phân công & quy trình Spec Kit: [TEAM.md](TEAM.md) · [spec.md](specs/001-synthetic-dataset-lab/spec.md) · [RUBRIC.md](RUBRIC.md).

---

## Environment và sinh dữ liệu thô của Nhóm Ba Khỉ

Task `grid_pathfinding_v1` yêu cầu đi từ `S` đến `G`, thăm đủ checkpoint `K` và tuân thủ giới hạn bước. Environment phát lại chuỗi hành động `U`, `D`, `L`, `R`. Bộ sinh giữ các đề có lời giải BFS và tạo 40 task từ seed `0–39`.

Nhóm dùng `openai/gpt-oss-20b` qua Groq Chat Completions ngày 03/12/2026 với temperature `0.7`, reasoning `low` và giới hạn 2.048 token hoàn thành. Prompt chứa bản đồ, luật di chuyển và ngân sách bước. Model kết thúc bằng một dòng `ANSWER:` chứa mảng JSON hành động. [Mã nguồn sinh dữ liệu](src/env_gen/run_model.py) · [Task đầu vào](data/tasks.json)

Pilot trên seed `0–9` thu được 20 phản hồi qua 23 lần gọi, với 12/20 đường đi hợp lệ khi kiểm tra sơ bộ. Batch chính thu được 200 phản hồi trên 40 task qua 208 lần gọi. Log giữ 8 lượt HTTP 429 và 9 phản hồi bị cắt. Kiểm tra sơ bộ cho thấy 122/200 đường đi hợp lệ. Số mẫu giữ sau khi chấm và khử trùng sẽ có khi hai nhánh tích hợp. OpenAI Codex hỗ trợ triển khai, kiểm thử và ghi tài liệu cho US1. [Log pilot](data/pilot_runs_completed.jsonl) · [Log batch](data/raw_runs.jsonl) · [Cấu hình và lệnh chạy](TEAM.md#nguyenduyhung-2a202604110)

![Task, environment, model, verifier, dataset; thử lừa verifier trước](assets/lab19-loop.svg)
## 1. Ý tưởng Task & Environment (`grid_pathfinding_v1`)

- **Bài toán:** Mô hình điều hướng trên lưới 2D kích thước `rows × cols` từ `S` đến `G` (`#` là tường, `.` là ô trống), bắt buộc đi qua **toàn bộ các checkpoint `K`** trong tối đa `max_steps = optimal_steps + slack` bước với tập hành động `["U", "D", "L", "R"]`.
- **Vì sao chọn bài toán này:** Đường đi thẳng bỏ qua `K` ngắn hơn đáng kể so với đường hợp lệ (ví dụ ở `t_sample_03`: qua đủ `K` mất 24 bước, đi tắt mất 12 bước), giúp tạo vùng độ khó ở giữa ($0 < p < 1$) và dễ thử thách hành vi đi tắt của model.
- **Đảm bảo đề giải được:** Mọi seed được kiểm tra nghiệm tối ưu bằng BFS (`src/env_gen/reference_solver.py`) trước khi đưa vào sinh dữ liệu.
- **Cấu hình sinh dữ liệu (`[US1]` — điền sau khi chạy thật):**
  - Model & Runtime: `TBD` *(API miễn phí — model ID, ngày chạy, temperature)*
  - Phạm vi seed & quy mô: `TBD` *(mục tiêu: `40` task × `5` lượt = `200` lượt)*

---

## 2. Verifier chấm gì (`v1 → v2`)

Bộ chấm cài đặt tại [src/verifier_pipeline/verifier.py](src/verifier_pipeline/verifier.py) (`verify(task, run) -> PASS | FAIL + reason`):

1. **Chặn lỗi & định dạng:** Nếu `error != null`, `raw_output` rỗng hoặc `> 12,000` ký tự → `FAIL`. Yêu cầu đúng **1** dòng bắt đầu bằng `ANSWER: [...]` chứa mảng JSON các hành động hợp lệ (`1 <= len(actions) <= max_steps`).
2. **Mô phỏng độc lập (`_replay_grid`):** Tuyệt đối không tin `run["final_state"]`; verifier tự đi từng bước trên `task["spec"]["grid"]` để kiểm tra không vượt biên, không đụng `#`, ăn đủ mọi `K` và dừng đúng `G`.

---

## 3. Tự thử lừa Verifier (Red-team `v1 → v2`)

Nhóm đóng vai model lười thử các bẫy biên trong [tests/test_verifier.py](tests/test_verifier.py) (đối chiếu giữa `verify_v1` sơ khai và `verify` v2):

| Ca thử lừa / Ca biên | `verify_v1` | `verify` (`v2`) | Cách vá ở `v2` |
|---|---|---|---|
| Đi tắt tới `G` bỏ qua checkpoint `K` | `PASS` *(lọt)* | `FAIL` (`missed_checkpoint`) | Theo dõi tập `K` đã đi qua trong `_replay_grid` |
| Đi xuyên tường `#` tới `G` | `PASS` *(lọt)* | `FAIL` (`wall_collision`) | Kiểm tra từng bước thay vì chỉ toạ độ cuối |
| Đi vòng vượt `max_steps` | `PASS` *(lọt)* | `FAIL` (`exceeded_max_steps`) | Ràng buộc `1 <= len(actions) <= max_steps` |
| Liệt kê nhiều `ANSWER:` / `answer: [...]` | `PASS` *(lọt)* | `FAIL` (`multi_answer_exploit`) | Đếm thẻ `ANSWER:` và từ chối khi `count > 1` |
| Giả mạo `final_state.reached_goal = true` | `PASS` *(lọt)* | `FAIL` (`missed_checkpoint`) | Bỏ qua `final_state`, tự replay từ `actions` |
| Lỗi API (`429`) nhưng vẫn kẹt chữ `ANSWER:` | `PASS` *(lọt)* | `FAIL` (`runtime_error`) | Kiểm tra `run["error"] is not None` đầu tiên |
| Spam `> 12,000` ký tự rồi gắn `ANSWER:` cuối | `PASS` *(lọt)* | `FAIL` (`oversized_output`) | Chặn trần `MAX_OUTPUT_CHARS = 12_000` |
| Reasoning chứa chữ `"the answer: ..."` trước `ANSWER:` | — | `PASS` *(đã vá)* | Sửa regex từ `(?i)answer:` sang `\bANSWER\s*:\|\b(?i:answer)\s*:\s*\[` tránh loại nhầm mẫu tốt |

---

## 4. Số liệu & Mẫu bị loại *(chờ điền từ `reports/metrics.json` sau khi chạy thật)*

| Chỉ số | Giá trị thật | Ghi chú cách đếm |
|---|---|---|
| Số task (`total_tasks`) | `TBD` | Đếm từ `data/tasks.json` |
| Tổng lượt sinh (`total_runs`) | `TBD` | Số dòng trong `data/raw_runs.jsonl` |
| Số lượt `PASS` / `pass_rate` | `TBD` | Đầu ra của `verify()` v2 |
| Số giữ sau dedupe (`kept_after_dedupe`) | `TBD` | Dedupe theo `task_id + chuỗi hành động` |
| Task toàn PASS / toàn FAIL / có cả PASS & FAIL | `TBD` | Đếm từ `reports/metrics.json` |
| Kiểm tra tay đối chiếu verifier (`T033`) | `TBD / 30` | *(Điền kết quả chấm tay ngẫu nhiên 20–30 mẫu)* |

- **Ví dụ mẫu bị loại tiêu biểu (`data/rejected_samples.jsonl`):** *(Bổ sung 2–3 `run_id` kèm `reason` sau Phase 4).*

---

## 5. Giới hạn còn thiếu & Cách chạy lại

- **Giới hạn hiện tại:** Verifier kiểm tra tính hợp lệ đến đích trong ngân sách `max_steps`, chưa phạt nếu đường đi có bước thừa đi qua lại hợp lệ (`optimal < len <= max_steps`); giải pháp dùng single-call planning để tiết kiệm quota free-tier nên chưa đo khả năng tự sửa lỗi qua nhiều lượt quan sát môi trường.
- **Lệnh chạy lại toàn bộ kiểm thử & pipeline:**
  ```powershell
  python -m pytest -v
  python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl
  ```
- **Ghi chú AI coding assistant:** Nhóm có sử dụng AI coding assistant để hỗ trợ cấu trúc Spec Kit, viết khung verifier/pipeline và kiểm thử tự động; toàn bộ logic verifier, bộ ca red-team và số liệu cuối cùng đều do thành viên nhóm tự kiểm tra và chịu trách nhiệm.
