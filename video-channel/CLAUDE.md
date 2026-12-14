<!-- TEMPLATE:DAU -->
# Nub

Ngôn ngữ video: en. Đọc trước khi làm việc: `channel/pipeline.md` (quy trình của chủ kênh), `channel/rules.md` (luật riêng), `docs/luat-khong-loi.md` (luật kỹ thuật). Thông tin kênh: `channel/interview.md`.

- Làm đúng thứ tự trong `channel/pipeline.md` và dừng ở các điểm duyệt ghi trong đó. Không thêm bước, không tự đổi phong cách.
- Chủ kênh đưa kịch bản → skill `kich-ban-ra-video` (một lệnh `tools/make_video.py`). Dựng tay từng cảnh thì dùng skill `video-pipeline`. Không render bản chưa qua `check`.
- Chủ kênh sửa lỗi nào thì ghi vào `channel/rules.md` ngay.
- Thiếu thông tin hoặc không chắc thì hỏi, không đoán.
- Hỏi trước khi cài phần mềm, tốn tiền, đăng hoặc gửi bất cứ thứ gì ra ngoài. Không nhận mật khẩu hay key qua chat, không ghi chúng vào thư mục này.
<!-- TEMPLATE:CUOI -->

## Ghi thêm của chủ kênh

- Giọng: `tools/tts_kokoro.py` (Kokoro, am_michael). Mô hình ở `tools/kokoro/` không nằm trong git; thiếu thì tải lại `kokoro-v1.0.onnx` và `voices-v1.0.bin` từ github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0.
- Bước `voice` đo mốc chữ bằng faster-whisper, mô hình tải từ huggingface.co lần đầu. Phiên đám mây chặn trang này thì phải mở mạng hoặc chạy trên máy chủ kênh; đừng lách bằng cách rải mốc chữ khi làm tập thật.
