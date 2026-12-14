# Quy trình của Nub

## Chủ kênh kể
Chủ kênh đưa ý tưởng → Claude làm từ đầu đến cuối (nghiên cứu, kịch bản, giọng, hình, dựng, master).
Dừng chờ duyệt: một lần, sau kịch bản. Chủ kênh tự bấm đăng lên YouTube.

## Bảng bước
Lệnh chạy từ thư mục `video-channel/`: `.venv/bin/python pipeline/video.py …`

| # | Bước | Ai làm | Công cụ / lệnh | Ra file gì | Duyệt |
|---|---|---|---|---|---|
| 1 | Đưa ý tưởng (một thuyết âm mưu) | Chủ kênh | chat | — | |
| 2 | Tìm hiểu: thuyết nói gì, ai tin, mốc sự kiện, chi tiết lạ | Claude | tìm trên web | `episodes/<tập>/BAN-GIAO.md` (ghi nguồn) | |
| 3 | Tạo tập | Claude | `new E01 slug "Title"` | `episodes/E01-slug/` | |
| 4 | Viết kịch bản tiếng Anh 10–15 phút (~1.500–2.200 từ), mỗi beat có lời + "Hình:" người que | Claude | `script E01` | `script.md`, `episode.json` | **Chủ kênh duyệt** |
| 5 | Làm giọng am_michael + đo mốc chữ | Claude | `voice E01` (Kokoro chạy trên máy) | `voice/*.wav`, `_build/pX/timing.json` | |
| 6 | Viết cảnh người que, kiểm lỗi, ảnh duyệt | Claude | `draft E01 pX` (sửa tới khi sạch, tự xem sheet) | `scenes_pX.py`, `review/pX-sheet.png` | Claude tự soát |
| 7 | Render | Claude | `render E01` | `_build/renders/*.mp4` | |
| 8 | Ghép nhạc, tiếng động, chuẩn âm lượng, đo file cuối | Claude | `master E01` | `final/E01-video.mp4`, `final/E01.srt` | |
| 9 | Gói đăng: tiêu đề, mô tả, tag | Claude | — | `final/E01-youtube.md` | |
| 10 | Xem video cuối và đăng YouTube | Chủ kênh | YouTube Studio | — | Chủ kênh |
