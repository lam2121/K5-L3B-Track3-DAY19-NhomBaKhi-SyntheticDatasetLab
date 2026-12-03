# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `NhomBaKhi`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): https://github.com/lam2121/K5-L3B-Track3-DAY19-NhomBaKhi-SyntheticDatasetLab
- Task nhóm chọn: Grid Pathfinding with Mandatory Checkpoints & Step Budget (`grid_pathfinding_v1`)

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên       | MSSV        | Vai                                              |
| --: | --------------- | ----------- | ------------------------------------------------ |
|   1 | Nguyễn Duy Hưng | 2A202604110 | Environment, Task & Sinh dữ liệu thô (`[US1]`)   |
|   2 | Nguyễn Văn Lâm  | 2A202604115 | Verifier, Red-team, Dataset & README (`[US2]`)   |
|   3 |                 |             |                                                  |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## NguyenDuyHung-2A202604110

### Phần việc phụ trách

Phần 1 (Environment, Task generator, Reference solver) và phần sinh dữ liệu thô trong Phần 2 (`[US1]`): `src/env_gen/env.py`, `src/env_gen/task_gen.py`, `src/env_gen/reference_solver.py`, `src/env_gen/run_model.py`, `data/tasks.json`, `data/raw_runs.jsonl`.

### Đóng góp cụ thể

- Xây environment tìm đường trên lưới. `reset(seed)` khởi tạo lại state của task đã nạp. `step(action)` nhận một trong bốn hướng `U`, `D`, `L`, `R` và ghi vị trí cùng checkpoint đã ghé. Lượt chạy kết thúc ở đích, khi gặp bước sai hoặc hết ngân sách.
- Dùng BFS trên cặp trạng thái vị trí và tập checkpoint đã ghé. Bộ sinh chỉ xuất lưới có đường hợp lệ và đặt `max_steps = optimal_steps + slack`. Tập chính gồm 40 task theo seed `0–39`.
- Chạy model `openai/gpt-oss-20b` qua Groq Chat Completions ngày 03/12/2026, temperature `0.7`, reasoning `low` và giới hạn 2.048 token hoàn thành. Prompt gửi lưới, luật, ngân sách và yêu cầu kết thúc bằng một dòng `ANSWER:` chứa mảng JSON các hành động.
- Pilot seed `0–9` có 20 phản hồi qua 23 lần gọi. Kiểm tra sơ bộ ghi nhận 18/20 đúng định dạng, 12/20 đường đi hợp lệ, 8/10 task có cả lượt hợp lệ lẫn lượt không hợp lệ và p90 là 4,16 giây. Runner ghi ngay từng lần gọi, gồm phản hồi nguyên văn, trace, thời gian và lỗi nếu có.
- Batch chính thu đủ 200 phản hồi, 5 cho mỗi task, qua 208 lần gọi. Có 8 lượt HTTP 429 và 9 phản hồi bị cắt do giới hạn token. Sau mỗi lần gián đoạn, runner tiếp tục các lượt còn thiếu trên cùng model và giữ các bản ghi cũ. Kiểm tra sơ bộ có 181/200 phản hồi đúng định dạng, 122/200 đường đi hợp lệ, 26/40 task có cả lượt hợp lệ lẫn lượt không hợp lệ và p90 phản hồi là 2,27 giây.
- Có sử dụng OpenAI Codex để hỗ trợ triển khai, kiểm thử và ghi tài liệu cho US1.

### Bằng chứng

- [Environment](src/env_gen/env.py), [BFS](src/env_gen/reference_solver.py), [bộ sinh task](src/env_gen/task_gen.py), [runner](src/env_gen/run_model.py), [dữ liệu task](data/tasks.json), [log pilot](data/pilot_runs_completed.jsonl) và [log batch](data/raw_runs.jsonl).
- Các commit trên `feat/us1-env-runner` gồm `c0af9ff` (environment), `560ffbe` (BFS), `4b276e9` (bộ sinh task và 40 task), `abdcb61` (runner), `2f22d02` (cấu hình `.env`) và `7494ffb` (khôi phục lượt thiếu sau khi chạy dở).
- Lệnh sinh lại đề là `python -m src.env_gen.task_gen`. Chạy test bằng `pytest -q`. Cần `GROQ_API_KEY` khi sinh phản hồi model qua API.
- Lệnh chạy batch ban đầu là `python -m src.env_gen.run_model --tasks data/tasks.json --output data/raw_runs.jsonl --rollouts 5 --interval 8 --retries 2`. Phiên cuối dùng `--resume-from` để ghi ra file mới, với `--interval 15 --retries 3 --max-retry-wait 1800`. Log bàn giao lưu toàn bộ 208 lần gọi. Khi chạy lại, chọn tên output mới.

## NguyenVanLam-2A202604115

### Phần việc phụ trách

Phần 1 (Verifier + Red-team) và phần chấm, lọc, thống kê, báo cáo trong Phần 2 (`[US2]`): `src/verifier_pipeline/verifier.py`, `src/verifier_pipeline/build_dataset.py`, `src/verifier_pipeline/metrics.py`, `tests/test_verifier.py`, `tests/test_pipeline.py`, `reproduce.py`, `data/verified_runs.jsonl`, `data/dataset.jsonl`, `data/rejected_samples.jsonl`, `reports/metrics.json`, `README.md`.

### Đóng góp cụ thể

- Thiết lập khung Spec Kit (`.specify/memory/constitution.md`, `specs/001-synthetic-dataset-lab/`) và khoá contract tách biên qua `data/raw_runs.jsonl` để hai thành viên làm độc lập không chờ nhau.
- Cài `verify(task, run)` (`v3`) tại `src/verifier_pipeline/verifier.py`: kiểm `error == null`, `raw_output` không rỗng và `<= 12,000` ký tự, bắt buộc đúng 1 dòng `ANSWER: [...]` (mảng hành động `U/D/L/R`, `1 <= len <= max_steps`), bỏ qua `final_state` và tự replay từng bước trên `spec["grid"]` (không đụng `#`, không vượt biên, dừng ngay khi vào `G`, không được vào `G` khi chưa đủ `K` và không có bước dư sau `G`).
- Thử lừa verifier qua `tests/test_verifier.py`: `verify_v1` bị lừa **7/7** ca exploit giả lập (bỏ `K`, xuyên tường `#`, vượt `max_steps`, nhiều `ANSWER:`, giả `final_state`, lỗi `http_429`, spam `> 12k` chars); `v2` chặn toàn bộ và vá lỗi regex bắt nhầm chữ `"the answer:"` trong giải thích; `v3` tiếp tục vá luật dừng ngay tại `G` phát hiện khi đối chiếu dữ liệu thật (chặn `5` ca đi qua `G` trước `K` và `3` ca bước dư sau `G`).
- Chấm & lọc toàn bộ `208` lượt từ `data/raw_runs.jsonl`: **`122 PASS`** (`58.65%`), **`86 FAIL`** (`wall_collision: 37`, `runtime_error: 17`, `empty_action_list: 10`, `missed_checkpoint: 10`, `out_of_bounds: 7`, `moves_after_goal: 3`, `goal_not_reached: 1`, `exceeded_max_steps: 1`), giữ **`77` mẫu PASS** sau khử trùng lặp `45` mẫu (`27` task mixed, `9` all PASS, `4` all FAIL đều giải được qua `reference_solver.py`).
- Kiểm tra tay ngẫu nhiên `30` mẫu (`seed=19`, `17 PASS / 13 FAIL`) từ `data/verified_runs.jsonl`: khớp **`30/30`** với `verifier` `v3`. Ví dụ mẫu bị loại: `t_0002_r0` (`wall_collision`), `t_0028_r0` (`missed_checkpoint`), `t_0013_r2` (`moves_after_goal`), `t_0004_r0` (`empty_action_list`).
- Có sử dụng AI coding assistant (**Antigravity**) để hỗ trợ thiết kế Spec Kit, viết code verifier/pipeline, bộ test red-team và tổng hợp tài liệu.

### Bằng chứng

- [Verifier](src/verifier_pipeline/verifier.py), [dataset builder](src/verifier_pipeline/build_dataset.py), [metrics](src/verifier_pipeline/metrics.py), [red-team tests](tests/test_verifier.py), [pipeline tests](tests/test_pipeline.py), [reproduce CLI](reproduce.py), [dataset giữ](data/dataset.jsonl), [mẫu bị loại](data/rejected_samples.jsonl), [số liệu](reports/metrics.json) và [báo cáo 1 trang](README.md).
- Các commit trên `main`: `c039e0f` (verifier & build_dataset), `5a90af9` (metrics), `5697ba2` (reproduce.py), `b4ada70` (pipeline E2E tests), `f302fae` (README skeleton), cộng các thay đổi bản vá `v3` và báo cáo hoàn thiện chuẩn bị commit cuối.
- Lệnh chạy lại toàn bộ kiểm thử và tính lại số liệu từ `data/raw_runs.jsonl` (offline, không cần API key): `python -m pytest -v` (20 passed), `python -m pytest src/env_gen -v` (49 passed), và `python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl`.
