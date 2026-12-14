# Quy trình của Nub

## Chủ kênh kể
Chủ kênh đưa **kịch bản** (tiếng Anh) → máy tự làm ra video dài ~15 phút. Chủ kênh xem video cuối và tự đăng YouTube.
(Trước đây: chủ kênh đưa ý tưởng, Claude viết kịch bản và dừng chờ duyệt. Từ 2026-12-14 đổi sang flow kịch bản → video.)

## Một lệnh
```
.venv/bin/python tools/make_video.py scripts/E01-ten.txt E01 "Tiêu đề"
```
Trong Claude Code: dán kịch bản và nói "làm video từ kịch bản này" (skill `kich-ban-ra-video`).

## Bảng bước (máy tự chạy)
| # | Bước | Ai làm | Công cụ / lệnh | Ra file gì | Duyệt |
|---|---|---|---|---|---|
| 1 | Đưa kịch bản | Chủ kênh | chat hoặc `scripts/*.txt` | `scripts/E01-*.txt` | |
| 2 | Chia câu thành beat, 24 beat/pack; đạo diễn tự chọn nền, nhân vật, đồ vật | máy | `make_video.py` → `channel/auto.py` | `episodes/E01-*/script.md` (dòng Hình: sửa được) | |
| 3 | Giọng am_michael + đo mốc chữ | máy | Kokoro + faster-whisper | `voice/*.wav`, `timing.json` | |
| 4 | Dựng cảnh, kiểm lỗi, tự giản lược beat lỗi | máy | `video.py build/check` | `_build/pX/` | |
| 5 | Render | máy | HyperFrames | `_build/renders/*.mp4` | |
| 6 | Nhạc (file đầu tiên trong `music/`), tiếng động, chuẩn −15 LUFS, đo file cuối | máy | `video.py master` | `final/E01-video.mp4`, `E01.srt` | |
| 7 | Gói đăng (mô tả + chapters) | máy | | `final/E01-youtube.md` | |
| 8 | Claude xem lướt khung hình, sửa dòng Hình: chỗ xấu, chạy lại | Claude | | | Claude tự soát |
| 9 | Xem video cuối, đăng YouTube | Chủ kênh | YouTube Studio | | **Chủ kênh** |
