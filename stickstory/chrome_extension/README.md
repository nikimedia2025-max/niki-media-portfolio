# Seven Video AI: extension Google Chrome

Anh đưa kịch bản (và file giọng đọc nếu có). Extension chia kịch bản thành cảnh, **Google Flow làm clip video cho từng cảnh**
(Ingredients to Video, kèm ảnh mẫu của đúng những nhân vật có trong cảnh), rồi **tự dựng thành video MP4** hoàn chỉnh.

## Hai cách làm
- **Có giọng đọc**: thêm file giọng, mỗi cảnh dài đúng đoạn giọng của nó. Clip dài hơn thì được cắt; ngắn hơn thì chạy chậm lại một chút
  (hoặc tới lui). Tiếng động của clip được để nhỏ dưới giọng.
- **Không cần giọng đọc**: chỉ cần kịch bản. Mỗi cảnh dài bằng clip của nó (mặc định 8 giây), âm thanh là tiếng động của clip
  (+ nhạc nền nếu có). Muốn Flow đọc luôn lời cảnh: Cài đặt › Lời trong clip › “Flow đọc lời cảnh”.

## Clip video hay hình tĩnh
Ô **3. Google Flow** có công tắc **🎬 Clip video / 🖼 Hình tĩnh**. Ở chế độ clip, mỗi cảnh có nút **🎬 Clip**: tắt ở cảnh nào thì
cảnh đó dùng hình tĩnh (Nano Banana, miễn phí) có hiệu ứng máy quay như bản cũ, đỡ tốn credit. Thanh Storyboard hiện số credit
ước tính (Veo 3.1 Lite khoảng 10 credit/clip; tài khoản miễn phí có 50 credit/ngày).

Khi chạy, extension tự chọn trên Flow: **Video › Ingredients**, mô hình **Veo 3.1 Lite**, khung **16:9**, **8 giây**, **1 kết quả**
(đổi trong Cài đặt). Mỗi clip thường mất 1–3 phút. Clip của cảnh nào chưa ưng: bấm **Tạo lại clip**, hoặc **Clip của tôi** để dùng
clip anh tự làm. **Tải clip + hình (.zip)** lấy toàn bộ clip từng cảnh để chỉnh tiếp trong CapCut.

## Cài đặt (2 phút)
1. Giải nén `seven-video-ai.zip` ra một thư mục (ví dụ `Documents/SevenVideoAI`).
2. Mở Chrome, vào `chrome://extensions`, bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** và chọn thư mục vừa giải nén.
4. Ghim icon Seven Video AI lên thanh công cụ. Bấm icon (hoặc nút vàng **▶ Seven Video AI** ở mép phải trang Flow) để mở
   Studio ở **cạnh phải tab Google Flow**. Kéo mép trái của thanh bên để đổi độ rộng; nút **A− / A+** (hoặc Ctrl −/+)
   để thu phóng; **⤢ Mở rộng** để mở Studio trong tab riêng khi cần màn hình lớn.
5. **Cài đặt** (đều là tuỳ chọn):
   - Anthropic API key: Claude chia cảnh thông minh hơn, viết prompt hình bằng tiếng Anh, chọn hiệu ứng và nhãn chữ.
     Không có key thì mỗi câu là một cảnh và prompt hình chính là câu đó.
   - Cách canh giọng: mặc định **theo khoảng lặng** (không cần key). Muốn chính xác từng chữ thì chọn
     ElevenLabs hoặc OpenAI và điền key của dịch vụ đó (nhận diện giọng nói, tốn rất ít).
   - Gemini API key chỉ cần khi chọn vẽ bằng Gemini API thay cho Google Flow.

## Làm một video
1. Mở **Google Flow** (flow.google.com) trong Chrome (đã đăng nhập) và mở một project, rồi mở Studio ở cạnh phải. Ô **3. Google Flow**
   chỉ hiện **● Đã kết nối Google Flow** khi Flow tạo ảnh được ngay (thấy ô prompt và nút Tạo); nếu chưa, ô hiện
   **○ Chưa kết nối** kèm lý do.
2. **Kịch bản + giọng đọc**: dán kịch bản, mỗi đoạn ý cách nhau một dòng trống. File giọng là **tuỳ chọn**: mp3, m4a, wav,
   ghi âm điện thoại (amr, 3gp), wma, flac, ogg, hoặc cả file video (extension tự lấy phần tiếng, chuyển đổi bằng ffmpeg có sẵn,
   chạy trên máy). Có file giọng thì kịch bản phải **đúng lời trong file**. **✕** để xoá file, **Đổi** để thay file khác.
3. **Nhân vật**: mỗi nhân vật một dòng: bấm ô ảnh để chọn ảnh mẫu (nền trắng, toàn thân), gõ tên và mô tả ngoại hình
   (tiếng Anh giúp đúng hơn). **＋ Thêm nhân vật** để thêm, **✕** để xoá, **★** để chọn nhân vật chính (người dẫn chuyện).
   Khi chia cảnh, mỗi cảnh tự được gắn những nhân vật có mặt (Claude chọn, hoặc theo tên được nhắc trong câu); ở từng cảnh có
   các nút tên để bật/tắt. Flow nhận ảnh mẫu (ingredient) của đúng những nhân vật trong cảnh đó, tối đa 3 người.
4. Bấm **▶ Tạo clip + dựng video**. Extension làm hết, không hỏi lại: chia cảnh (và canh theo giọng nếu có), mở project nếu
   Flow đang ở trang chủ, chọn chế độ, rồi điền prompt, bấm Tạo, lấy clip về lần lượt từng cảnh, cuối cùng dựng video.
   Đừng đóng tab Flow hay thao tác trên đó khi đang chạy. Cảnh nào lỗi thì để trống và chạy tiếp; xong thì bấm **Tạo lại clip**.
   Hết credit thì extension dừng phần clip và báo. Kéo thanh **Nghỉ giữa 2 lần tạo trên Flow** để chỉnh thời gian nghỉ.
   Trong lúc chạy, Chrome hiện thanh “Seven Video AI đang gỡ lỗi trình duyệt này”: đó là cách extension gõ prompt và bấm nút
   như người thật (Flow bỏ qua cú bấm từ script). **Đừng bấm Huỷ** trên thanh đó; nó tự tắt khi chạy xong.
   Video được lưu vào Downloads/SevenVideoAI.
5. Muốn kiểm tra trước: bấm **Chia cảnh**, sửa lời / mô tả cảnh / **chuyển động trong clip** ở từng cảnh, rồi **Chỉ tạo clip/hình**
   và **Xem thử**. Có giọng: cảnh nào đổi sớm hoặc muộn thì sửa ô **Bắt đầu (giây)** của cảnh đó.

## Canh giọng hoạt động thế nào
- **Theo khoảng lặng**: extension tìm các chỗ ngừng trong file giọng, ước lượng mỗi câu nằm đâu theo độ dài chữ,
  rồi đặt điểm chuyển cảnh vào chỗ ngừng gần nhất. Hình mới hiện ra ngay trước khi câu mới bắt đầu.
  Đọc rõ, có ngắt nghỉ giữa các câu thì khớp rất tốt.
- **Theo từng chữ** (ElevenLabs/OpenAI): extension nén giọng thành file nhỏ trước khi gửi (19 phút ≈ 3,6 MB), nên
  không vướng giới hạn 25 MB của OpenAI; biết chính xác thời điểm từng chữ, nên khớp đúng câu dù anh đọc liền.

## Hiệu ứng tự động (theo video mẫu)
- Mỗi câu một hình, cắt cứng đúng lúc chuyển câu.
- Zoom chậm vào / kéo ra / lia ngang / lia lên / rung khi hoảng loạn (Claude chọn theo nội dung; chỉnh tay được).
- Nhãn chữ (số liệu, tên, năm) bật lên ở giữa phía trên.
- Tuỳ chọn: phụ đề gắn vào video, nhạc nền tự nhỏ lại khi có giọng nói (thêm, đổi hoặc xoá nhạc nền ở ô Nhạc nền).

## Lưu ý
- Google Flow **không có API công khai**. Extension điều khiển trang Flow như người dùng (chọn chế độ, điền prompt, bấm Tạo,
  lấy clip/hình mới xuất hiện). Nếu ô Google Flow báo “Chưa tự chọn được …” thì chọn tay mục đó trên Flow một lần. Nếu Google đổi giao diện Flow mà extension không bấm được, báo để cập nhật extension. Việc tạo hình dùng lượt/credit
  trong tài khoản Google của anh; hãy dùng đúng theo điều khoản của Google Flow. Nếu cần ổn định cho số lượng lớn,
  chọn **Gemini API** (có API chính thức).
- Gửi kèm ảnh nhân vật: extension đưa ảnh vào ô tải ảnh của Flow. Nếu Flow của anh không nhận cách này, tắt tuỳ chọn
  trong Cài đặt và thêm nhân vật làm “ingredient” trong project Flow bằng tay.
- Video: H.264 + AAC (Chrome trên Windows/Mac). Nếu máy không mã hoá được AAC, âm thanh dùng Opus.
- Muốn chỉnh tiếp trong CapCut: kéo MP4 + file SRT vào CapCut, hoặc **Tải toàn bộ hình (.zip)**.

## Ô Google Flow báo “Chưa kết nối”?
- Extension tìm tab có chữ “Flow” trong địa chỉ hoặc tiêu đề, trong cùng Chrome (cùng profile) với Studio.
- Sau khi cập nhật extension (bấm ↻ ở `chrome://extensions`), nhấn F5 tab Flow một lần.
