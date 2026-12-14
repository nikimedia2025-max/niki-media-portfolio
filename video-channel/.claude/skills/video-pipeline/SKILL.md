---
name: video-pipeline
description: Dựng một tập video từ kịch bản tới file đăng: giọng, cảnh, kiểm lỗi, render, master. Dùng khi làm, sửa hoặc kiểm một tập.
---
# Dựng một tập

Thứ tự, người làm và điểm duyệt: `channel/pipeline.md`. Phần dưới chỉ là máy dựng; gọi `.venv/bin/python pipeline/video.py`.

| Lệnh | Việc của bạn trước đó |
|---|---|
| `new E01 slug "Tiêu đề" [Short]` | |
| `script E01` | viết `script.md`; mỗi beat có lời và có "Hình:" |
| `voice E01` | `files`: bỏ giọng vào `voice/` (`p1b01.wav` từng beat, hoặc `p1.wav` cả pack) |
| `draft E01 p1` | viết `scenes_p1.py`; công cụ ở docstring `pipeline/lib/scene.py` |
| `render E01` | sheet đã được duyệt |
| `master E01` | `episode.json` → `"music": "ten-file.mp3"` (trong `music/`); tiếng động: `sfx/<tên>/` ứng với `s.cue("<tên>", t)` |

- Đọc `docs/luat-khong-loi.md` và `channel/rules.md` trước khi viết cảnh, soát lại trước khi gửi.
- Sửa một beat thì chỉ dựng lại pack đó: `draft E01 p2` → `render E01 p2` → `master E01`.
- `render` từ chối bản chưa qua `check`. Không tìm cách lách; `s.ok()` chỉ sau khi đã mở khung ra xem.
- Cuối phiên cập nhật `BAN-GIAO.md`. `_build/` xoá được; `voice/` và `media/` thì không.
