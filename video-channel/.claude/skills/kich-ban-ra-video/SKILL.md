---
name: kich-ban-ra-video
description: Chủ kênh Nub đưa kịch bản (dán vào chat hoặc file) → tự làm ra video hoàn chỉnh bằng một lệnh. Dùng khi người dùng gửi kịch bản, nói "làm video từ kịch bản này", "ra video", "dựng tập".
---
# Kịch bản → video (Nub)

1. **Lưu kịch bản** nguyên văn vào `scripts/<mã>-<slug>.txt` (tiếng Anh, đoạn cách nhau dòng trống). Không sửa lời của chủ kênh. Mã tập: số tiếp theo sau tập lớn nhất trong `episodes/` (E01, E02…). Tiêu đề: hỏi nếu chủ kênh chưa đưa.
2. **Soát nhanh nội dung** theo `channel/rules.md` (khẳng định gán cho người tin; đề tài y tế/bầu cử/người thật cụ thể thì báo trước). Có vấn đề thì hỏi, không tự sửa.
   Ước thời lượng: ~150 từ/phút → 15 phút ≈ 2.200 từ. Báo nếu kịch bản quá ngắn/dài.
3. **Chạy** (nền, lâu: 15 phút video ≈ 45–60 phút):
   `.venv/bin/python tools/make_video.py scripts/<file>.txt E01 "Tiêu đề"`
   Không tải được mô hình nghe chữ (huggingface.co bị chặn) thì báo chủ kênh; chỉ dùng `--no-align` cho bản thử và nói rõ chữ có thể lệch giọng.
4. **Tự xem** trước khi báo: trích 8–10 khung từ `final/<mã>-video.mp4` (ffmpeg -ss), xem chữ có đè, có cảnh nào trống/xấu. Cảnh nào chưa đẹp: sửa dòng `Hình:` của beat đó trong `episodes/<tập>/script.md` (cú pháp ở đầu `channel/auto.py`) rồi chạy lại cùng lệnh — giọng đã làm được giữ lại.
5. **Giao**: đường dẫn `final/<mã>-video.mp4`, `<mã>.srt`, `<mã>-youtube.md`; nói phần nào chưa kiểm (nhạc thiếu, mốc chữ ước lượng…). Chủ kênh tự xem và tự đăng.
