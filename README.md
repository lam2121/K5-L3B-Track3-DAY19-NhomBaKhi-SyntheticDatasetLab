# LAB 19 · Dataset từ environment của bạn

**Dựng một environment nhỏ có verifier, rồi dùng nó để sinh và lọc một dataset của riêng bạn.**

Đề tài, công cụ, model, ngôn ngữ, cách làm: bạn chọn. Không có starter pack, không có bước bắt buộc.
Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

## Environment và sinh dữ liệu thô của Nhóm Ba Khỉ

Task `grid_pathfinding_v1` yêu cầu đi từ `S` đến `G`, thăm đủ checkpoint `K` và tuân thủ giới hạn bước. Environment phát lại chuỗi hành động `U`, `D`, `L`, `R`. Bộ sinh giữ các đề có lời giải BFS và tạo 40 task từ seed `0–39`.

Nhóm dùng `openai/gpt-oss-20b` qua Groq Chat Completions ngày 03/12/2026 với temperature `0.7`, reasoning `low` và giới hạn 2.048 token hoàn thành. Prompt chứa bản đồ, luật di chuyển và ngân sách bước. Model kết thúc bằng một dòng `ANSWER:` chứa mảng JSON hành động. [Mã nguồn sinh dữ liệu](src/env_gen/run_model.py) · [Task đầu vào](data/tasks.json)

Pilot trên seed `0–9` thu được 20 phản hồi qua 23 lần gọi, với 12/20 đường đi hợp lệ khi kiểm tra sơ bộ. Batch chính thu được 200 phản hồi trên 40 task qua 208 lần gọi. Log giữ 8 lượt HTTP 429 và 9 phản hồi bị cắt. Kiểm tra sơ bộ cho thấy 122/200 đường đi hợp lệ. Số mẫu giữ sau khi chấm và khử trùng sẽ có khi hai nhánh tích hợp. OpenAI Codex hỗ trợ triển khai, kiểm thử và ghi tài liệu cho US1. [Log pilot](data/pilot_runs_completed.jsonl) · [Log batch](data/raw_runs.jsonl) · [Cấu hình và lệnh chạy](TEAM.md#nguyenduyhung-2a202604110)

![Task, environment, model, verifier, dataset; thử lừa verifier trước](assets/lab19-loop.svg)

## Hai phần

1. **Environment.** Một chỗ để model làm việc, và code biết thế nào là đúng.
   Tự hỏi: code chấm được không? Model có lúc đúng lúc sai không? Lừa được verifier không?
2. **Dataset.** Cho model chạy trong đó nhiều lần, giữ những gì verifier chấp nhận.

![Nhiều lượt chạy qua verifier; giữ một phần, phần bị loại có lý do](assets/lab19-funnel.svg)

### Vì sao chọn độ khó ở giữa

Task mà model luôn đúng hoặc luôn sai cho cùng một kết quả ở mọi lượt, nên verifier không phân biệt được gì.
Hình dưới tính tỉ lệ task có cả PASS lẫn FAIL theo pass rate *p* và số lượt *k*: `1 − pᵏ − (1 − p)ᵏ`.

![Tỉ lệ task có cả PASS lẫn FAIL theo pass rate và số lượt](assets/lab19-passrate.svg)

## Nộp ba thứ, kể cả những gì không chạy

![Ba thứ cần nộp: code, dataset, README](assets/lab19-deliverables.svg)

Miễn phí, máy chấm được, đo trung thực. Không cộng điểm cho dataset lớn. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Guide tương tác

Mở [`guide/index.html`](guide/index.html) trong trình duyệt (chạy offline): định hướng hai phần, vài trang
"hiểu thêm" có tương tác, công cụ, cách nộp, **24 tài liệu đọc thêm** và hỏi đáp.

[![Guide tương tác LAB 19](assets/guide-preview.png)](guide/index.html)
