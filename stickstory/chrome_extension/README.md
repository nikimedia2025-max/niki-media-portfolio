# StickStory Studio — extension Google Chrome

Anh tự viết kịch bản và tự làm file giọng đọc. Extension làm phần còn lại:
chia kịch bản thành cảnh → **canh từng cảnh khớp với giọng trong file** → **Google Flow vẽ hình** (tự điền prompt,
tự bấm Tạo, tự tải hình về) → **dựng video MP4** có hiệu ứng, dùng đúng file giọng của anh làm âm thanh.

## Cài đặt (2 phút)
1. Giải nén `stickstory-extension.zip` ra một thư mục (ví dụ `Documents/StickStory`).
2. Mở Chrome, vào `chrome://extensions`, bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** và chọn thư mục vừa giải nén.
4. Ghim icon StickStory lên thanh công cụ, bấm vào để mở **StickStory Studio**.
5. **Cài đặt** (đều là tuỳ chọn):
   - Anthropic API key: Claude chia cảnh thông minh hơn, viết prompt hình bằng tiếng Anh, chọn hiệu ứng và nhãn chữ.
     Không có key thì mỗi câu là một cảnh và prompt hình chính là câu đó.
   - Cách canh giọng: mặc định **theo khoảng lặng** (không cần key). Muốn chính xác từng chữ thì chọn
     ElevenLabs hoặc OpenAI và điền key của dịch vụ đó (nhận diện giọng nói, tốn rất ít).
   - Gemini API key chỉ cần khi chọn vẽ bằng Gemini API thay cho Google Flow.

## Làm một video
1. **Kịch bản + giọng đọc**: chọn file giọng (mp3, wav, m4a…), dán kịch bản **đúng lời trong file**, mỗi đoạn ý cách
   nhau một dòng trống. Bấm **Chia cảnh + canh theo giọng**.
2. **Nhân vật**: tải 1 ảnh mẫu (nền trắng, toàn thân), đặt tên, mô tả ngoại hình.
3. **Google Flow**: chỉ cần đăng nhập Google Flow một lần trong Chrome này. Không phải tự mở project, chọn mô hình hay
   dạy vị trí: khi bấm tạo hình, extension tự mở Flow ở cửa sổ riêng, tự mở project, chọn **Nano Banana** khung **16:9**
   (đổi trong Cài đặt), rồi tự điền prompt, bấm Tạo, lấy hình về, lần lượt từng cảnh.
4. Bấm **Xem thử khớp giọng** để nghe giọng và xem cảnh đổi theo. Cảnh nào đổi sớm hoặc muộn: sửa ô
   **Bắt đầu (giây)** của cảnh đó (bấm vào hình của cảnh để nhảy giọng tới đúng chỗ).
5. Bấm **▶ Tạo hình + dựng video**. Đừng thu nhỏ hay đóng cửa sổ Flow, và đừng thao tác trên đó khi đang chạy.
   Cảnh nào lỗi thì để trống và chạy tiếp; xong thì bấm **Tạo lại hình** ở cảnh đó.
   Video được lưu vào Downloads/StickStory, dài đúng bằng file giọng (cộng 0,6 giây cuối).
6. Cảnh nào chưa ưng: sửa mô tả hình rồi **Tạo lại hình**, hoặc **Ảnh của tôi** để dùng ảnh anh tự tải từ Flow.
   Bấm **Chỉ dựng video** để dựng lại. Đổi file giọng thì cảnh được canh lại tự động.

## Canh giọng hoạt động thế nào
- **Theo khoảng lặng**: extension tìm các chỗ ngừng trong file giọng, ước lượng mỗi câu nằm đâu theo độ dài chữ,
  rồi đặt điểm chuyển cảnh vào chỗ ngừng gần nhất. Hình mới hiện ra ngay trước khi câu mới bắt đầu.
  Đọc rõ, có ngắt nghỉ giữa các câu thì khớp rất tốt.
- **Theo từng chữ** (ElevenLabs/OpenAI): biết chính xác thời điểm từng chữ, nên khớp đúng câu dù anh đọc liền.

## Hiệu ứng tự động (theo video mẫu)
- Mỗi câu một hình, cắt cứng đúng lúc chuyển câu.
- Zoom chậm vào / kéo ra / lia ngang / lia lên / rung khi hoảng loạn (Claude chọn theo nội dung; chỉnh tay được).
- Nhãn chữ (số liệu, tên, năm) bật lên ở giữa phía trên.
- Tuỳ chọn: phụ đề gắn vào video, nhạc nền tự nhỏ lại khi có giọng nói.

## Lưu ý
- Google Flow **không có API công khai**. Extension điều khiển trang Flow như người dùng (điền prompt, bấm Tạo,
  lấy hình mới xuất hiện). Nếu Google đổi giao diện Flow, dùng **Dạy vị trí** lại. Việc tạo hình dùng lượt/credit
  trong tài khoản Google của anh; hãy dùng đúng theo điều khoản của Google Flow. Nếu cần ổn định cho số lượng lớn,
  chọn **Gemini API** (có API chính thức).
- Gửi kèm ảnh nhân vật: extension đưa ảnh vào ô tải ảnh của Flow. Nếu Flow của anh không nhận cách này, tắt tuỳ chọn
  trong Cài đặt và thêm nhân vật làm “ingredient” trong project Flow bằng tay.
- Video: H.264 + AAC (Chrome trên Windows/Mac). Nếu máy không mã hoá được AAC, âm thanh dùng Opus.
- Muốn chỉnh tiếp trong CapCut: kéo MP4 + file SRT vào CapCut, hoặc **Tải toàn bộ hình (.zip)**.

## Không kết nối được Google Flow?
Bấm **Kiểm tra** và đọc dòng báo bên dưới:
- **“Chưa thấy tab Google Flow”**: extension tìm tab có chữ “Flow” trong địa chỉ hoặc tiêu đề, mở trong cùng Chrome
  (cùng profile) với Studio.
- **“Đã kết nối nhưng chưa thấy ô nhập prompt”**: anh đang ở trang chủ Flow. Mở hoặc tạo một **project**, rồi bấm
  Kiểm tra lại. Vẫn không được thì bấm **Dạy vị trí**, chuyển sang tab Flow, bấm vào ô prompt rồi bấm nút Tạo.
- **“Tab Flow không trả lời”**: nhấn F5 trên tab Flow, chờ trang hiện xong, bấm Kiểm tra lại.
- Sau khi cập nhật extension (bấm ↻ ở `chrome://extensions`), cũng nên F5 tab Flow một lần.
- Lần đầu bấm **Kiểm tra**, Chrome có thể hỏi cho phép extension truy cập trang Flow: chọn **Cho phép (Allow)**.
