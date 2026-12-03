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

*(Điền sau khi hoàn thành `[US1]`)*: Mô tả task/environment (`reset`, `actions`, `step`), cách `reference_solver.py` đảm bảo 100% seed giải được, cấu hình model & pilot calibration, và số lượt đã sinh ra `data/raw_runs.jsonl`. Nếu dùng AI coding assistant, ghi một dòng ở đây và trong README.

### Bằng chứng

*(Điền đường dẫn file, mã commit trên nhánh `feat/us1-env-runner` / `main`, lệnh chạy sinh dữ liệu hoặc phần chưa chạy nếu có.)*

## NguyenVanLam-2A202604115

### Phần việc phụ trách

Phần 1 (Verifier + Red-team) và phần chấm, lọc, thống kê, báo cáo trong Phần 2 (`[US2]`): `src/verifier_pipeline/verifier.py`, `src/verifier_pipeline/build_dataset.py`, `src/verifier_pipeline/metrics.py`, `tests/test_verifier.py`, `tests/test_pipeline.py`, `reproduce.py`, `data/dataset.jsonl`, `data/rejected_samples.jsonl`, `reports/metrics.json`, `README.md`.

### Đóng góp cụ thể

*(Điền sau khi hoàn thành `[US2]` & `[US3]`)*: Verifier kiểm tra điều kiện gì; các ca đã thử lừa verifier (v1 lọt ca nào, v2 đã vá thế nào); số lượt sinh, số PASS, số giữ sau dedupe, vài mẫu bị loại kèm lý do, và kết quả kiểm tra chéo 20–30 mẫu. Nếu dùng AI coding assistant, ghi một dòng ở đây và trong README.

### Bằng chứng

*(Điền đường dẫn file, mã commit trên nhánh `feat/us2-verifier-pipeline` / `main`, lệnh `python reproduce.py --tasks data/tasks.json --runs data/raw_runs.jsonl` để người khác tính lại được toàn bộ số liệu, hoặc ghi rõ phần chưa chạy nếu có.)*
