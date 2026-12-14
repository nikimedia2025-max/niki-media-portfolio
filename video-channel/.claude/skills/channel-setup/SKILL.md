---
name: channel-setup
description: Phỏng vấn chủ kênh rồi cài template theo quy trình của họ. Dùng khi CLAUDE.md còn ghi "CHƯA CÀI ĐẶT", khi người dùng nói "bắt đầu", "cài kênh", "setup", hoặc muốn đổi quy trình, phong cách, cách làm giọng.
---
# Phỏng vấn và cài

Template này không có phong cách, dịch vụ hay key nào. Mọi thứ lấy từ chủ kênh. Nói bằng ngôn ngữ của họ.

1. **Xem tình trạng:** `python3 setup/setup.py status`.
2. **Phỏng vấn** theo `setup/interview.json`, từng nhóm một.
   - Điều họ đã kể thì điền luôn và đọc lại, không hỏi lại. Câu có `choices` thì dùng nút bấm.
   - Nhóm 2 là chính: để họ kể tự do, rồi hỏi đào vào chỗ hổng: đầu vào của bước này là gì, ra file gì, ai kiểm, hay kẹt ở đâu? Hỏi tới khi vẽ được bảng bước không còn ô trống.
   - Trả lời mơ hồ thì hỏi xin ví dụ cụ thể. Không đưa phong cách hay quy trình mẫu trừ khi họ nhờ gợi ý.
   - Không nhận key hay mật khẩu. Công cụ cần đăng nhập thì họ tự dùng hoặc tự cấu hình ngoài thư mục này.
3. **Ghi** `channel.json` (khoá có dấu chấm là lồng nhau), `setup.py validate`, đọc lại tóm tắt cho họ xác nhận.
4. **Cài:** thiếu Node, ffmpeg, Chrome thì hỏi trước khi cài. `setup.py install` rồi `setup.py apply`.
5. **Điền `channel/pipeline.md`**: bảng bước theo đúng lời họ. Bước nào họ làm bằng công cụ khác thì giữ công cụ đó; máy dựng chỉ nhận phần họ muốn giao. Họ duyệt bảng này.
6. **Viết `channel/style.css`** từ câu trả lời nhóm 4 và mẫu họ gửi. Giữ đủ các class `title`, `card`, `cap` và các biến `--bg --ink --accent --card --font`. Font phải được phép dùng và đủ dấu. Xoá dòng CHUA-CO-PHONG-CACH.
7. **Dựng thử** `video.py new E00 chay-thu "Test"` bằng một câu thật của kênh, gửi ảnh `review/p1-sheet.png`. Sửa tới khi họ duyệt phong cách.
8. **Báo:** đã cài gì, còn thiếu gì, bước kế tiếp theo quy trình của họ.
