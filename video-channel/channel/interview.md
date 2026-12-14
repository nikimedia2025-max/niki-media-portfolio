# Nub — câu trả lời của chủ kênh

Sinh từ channel.json; sửa ở đó rồi chạy `setup.py apply`.

## 1. Kênh
- **Kênh tên gì?**
  Nub
- **Video nói tiếng gì? (mã 2 chữ: vi, en, ja…)**
  en
- **Ai xem? Họ đang gặp chuyện gì khi bấm vào video?**
  Người nói tiếng Anh, chủ yếu ở Mỹ, quan tâm tới các thuyết âm mưu
- **Xem xong một tập, người xem có được gì mà kênh khác không cho?**
  Kể chuyện cuốn: không khí bí ẩn, kể như phim tài liệu khiến người xem muốn xem tập tiếp
- **Làm video dài (16:9), video ngắn (9:16), hay cả hai? Mỗi loại dài bao nhiêu?**
  Video dài 16:9, 10–15 phút

## 2. Quy trình của bạn
- **Kể từng bước bạn đang làm (hoặc muốn làm) một video, từ ý tưởng tới lúc đăng.**
  Chủ kênh đưa ý tưởng → Claude làm từ đầu đến cuối (nghiên cứu, kịch bản, giọng, hình, dựng, master)
- **Trong các bước đó, bước nào giao Claude, bước nào bạn tự làm?**
  Claude làm toàn bộ; chủ kênh chỉ đưa ý tưởng
- **Dừng lại chờ bạn duyệt ở những điểm nào?**
  Dừng chờ duyệt sau kịch bản; sau đó Claude làm tiếp tới video cuối
- **Đang dùng công cụ, phần mềm, dịch vụ nào? Mỗi cái dùng cho việc gì?**
  _chưa trả lời_
- **Lấy đề tài và thông tin từ đâu? Một thông tin phải kiểm thế nào mới được dùng?**
  Kể thuyết âm mưu theo góc nhìn người tin, không phản biện. Mọi khẳng định gán cho người tin ('theorists claim…'), không nói như sự thật đã kiểm chứng.

## 3. Giọng và âm thanh
- **Giọng đọc đến từ đâu?**
  command
- **Lệnh đó là gì? Dùng {text} cho file chứa lời, {out} cho file âm thanh phải tạo.**
  .venv/bin/python tools/tts_kokoro.py {text} {out}
- **Nhạc và tiếng động lấy ở đâu, có quyền dùng cho video kiếm tiền không?**
  YouTube Audio Library (nhạc được phép dùng kiếm tiền); chủ kênh bỏ file vào music/ và sfx/

## 4. Hình
- **Kênh trông như thế nào? Tả bằng lời, hoặc gửi ảnh/video/link mẫu bạn thích và nói rõ thích điểm gì.**
  Hoạt hình người que (stick figure), đồ hoạ gần gũi, thân thiện; không khí bí ẩn của chuyện thuyết âm mưu nhưng không u ám, đáng sợ
- **Đã có sẵn logo, màu, font, nhân vật, mẫu thiết kế nào chưa? File để ở đâu?**
  _chưa trả lời_
- **Thứ gì tuyệt đối không được xuất hiện?**
  _chưa trả lời_
- **Hình chủ yếu là gì: tự quay, ảnh/video tư liệu, màn hình máy, đồ hoạ dựng bằng code? Nguồn nào được phép dùng?**
  Đồ hoạ dựng bằng code: người que SVG chuyển động, chữ, sơ đồ, bản đồ, đồ vật vẽ nét. Không dùng ảnh/video tư liệu có bản quyền.

## 5. Luật riêng và đăng
- **Những lỗi nào từng làm bạn phải sửa đi sửa lại?**
  _chưa trả lời_
- **Điều gì video nào cũng bắt buộc phải có?**
  _chưa trả lời_
- **Đăng ở đâu, bao lâu một video, ai bấm đăng?**
  YouTube (tần suất: chưa rõ). Chủ kênh tự bấm đăng; Claude chuẩn bị file video + phụ đề .srt
- **Khi đăng cần chuẩn bị những gì (tiêu đề, mô tả, ảnh bìa, phụ đề…)? Theo mẫu nào của bạn?**
  _chưa trả lời_
