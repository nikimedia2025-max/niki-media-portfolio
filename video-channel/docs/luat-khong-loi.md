# Luật dựng video không lỗi

Chỉ là luật kỹ thuật, không quy định phong cách. Cột "máy bắt" = `check`, `sheet` hoặc `master` tự phát hiện; còn lại phải tự soát bằng mắt và tai.

## Chữ
| Luật | Máy bắt |
|---|---|
| Chữ không đè chữ, không đè ảnh/vật; chừa ít nhất 12 px | ✓ |
| Chữ nằm trong khung nào thì phải là con của khung đó (`s.card`), không đặt hai lớp rời chồng nhau | ✓ khi tràn |
| Chữ trong vùng an toàn. 16:9: x 80–1840, y 70–960. 9:16: x 48–1032, y 250–1590, tránh cột nút phải (x > 900 khi y > 1030) | ✓ |
| Câu dài phải truyền `w` để xuống dòng (máy tự chia đều các dòng) | tràn ✓ |
| Font phải có file trong `channel/fonts/` và đủ dấu của ngôn ngữ kênh | thiếu font ✓, thiếu dấu ✗ |
| Chữ trên hình khớp lời đang đọc, hiện đúng từ: dùng `s.at("từ")`, không gõ số giây | ✗ |

## Hình
| Luật | Máy bắt |
|---|---|
| Không vật nào bị mép khung cắt ngoài ý muốn | ✓ |
| Hai vật không đè nhau nếu không chủ đích | ✓ |
| Không khung trống; chủ thể có mặt ngay đầu cảnh | trống ✓ |
| Không đứng yên quá 4 giây | ✓ |
| Vật phóng to thì tính va chạm ở kích thước lớn nhất | ✓ |
| Một node chỉ có một chuyển động cho mỗi thuộc tính tại một thời điểm; hai tween cùng sửa x/y/scale sẽ giật | ✗ |
| Không dùng `Math.random`, `setTimeout`, CSS animation: render lấy từng khung nên kết quả sai hoặc nhấp nháy. Mọi thứ nằm trên `tl` | ✗ |
| Vật thật phải đúng cấu tạo và chiều chuyển động. Không chắc thì tìm ảnh thật hoặc hỏi | ✗ |
| Cảnh dài hơn 8 giây: ẩn nhóm cũ rồi mới hiện nhóm mới | chồng ✓ |

## Chuyển cảnh
- Cảnh mới vào trước lời 0,3 giây; cảnh cũ ở lại tới khi phủ xong, nên không hở nền.
- Cảnh đầu mỗi pack luôn cắt thẳng vì pack render riêng.
- Không đặt sự kiện quan trọng trong 0,5 giây đầu cảnh có chuyển cảnh.

## Tiếng
| Luật | Máy bắt |
|---|---|
| Giọng khớp kịch bản; dưới 85% thì nghe lại | ✓ |
| Không lặng quá 1,5 giây ngoài ý muốn | ✓ |
| Nghe lại tên riêng, số, viết tắt. Sai thì sửa dòng `Đọc:`, giữ lời đúng ở `>` | ✗ |
| Đổi lời thì chạy lại `voice` rồi `build` | ✓ |
| Nhạc tự hạ khi có lời; video dài −15 LUFS, ngắn −14, đỉnh ≤ −1 dB | ✓ |
| Nhạc, tiếng động, ảnh, video: có quyền dùng, ghi nguồn vào BAN-GIAO.md | ✗ |

## Trước khi gửi duyệt
1. `draft` sạch. Dòng "XEM" phải mở khung thật ra nhìn; đúng chủ đích mới ghi `s.ok("<id>")` (cả dãy `box0`, `box1`…: `s.ok("box*")`).
2. Xem `review/pX-sheet.png` **cỡ lớn**, từng beat.
3. Sau `master`: xem cả video có tiếng. Máy không thấy mọi lỗi.
4. Đối chiếu `channel/rules.md`: lỗi cũ có lặp lại không.
5. Nói thẳng phần nào chưa kiểm.
