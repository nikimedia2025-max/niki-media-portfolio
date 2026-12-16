# StickStory Studio — extension Google Chrome

Anh tự viết kịch bản và tự làm file giọng đọc. Extension làm phần còn lại:
chia kịch bản thành cảnh → **canh từng cảnh khớp với giọng trong file** → **Google Flow vẽ hình** (tự điền prompt,
tự bấm Tạo, tự tải hình về) → **dựng video MP4** có hiệu ứng, dùng đúng file giọng của anh làm âm thanh.

## Cài đặt (2 phút)
1. Giải nén `stickstory-extension.zip` ra một thư mục (ví dụ `Documents/StickStory`).
2. Mở Chrome, vào `chrome://extensions`, bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** và chọn thư mục vừa giải nén.
4. Ghim icon StickStory lên thanh công cụ. Bấm icon (hoặc nút vàng **▶ StickStory** ở mép phải trang Flow) để mở
   Studio ở **cạnh phải tab Google Flow**. Kéo mép trái của thanh bên để đổi độ rộng; nút **A− / A+** (hoặc Ctrl −/+)
   để thu phóng; **⤢ Mở rộng** để mở Studio trong tab riêng khi cần màn hình lớn.
5. **Cài đặt** (đều là tuỳ chọn):
   - Anthropic API key: Claude chia cảnh thông minh hơn, viết prompt hình bằng tiếng Anh, chọn hiệu ứng và nhãn chữ.
     Không có key thì mỗi câu là một cảnh và prompt hình chính là câu đó.
   - Cách canh giọng: mặc định **theo khoảng lặng** (không cần key). Muốn chính xác từng chữ thì chọn
     ElevenLabs hoặc OpenAI và điền key của dịch vụ đó (nhận diện giọng nói, tốn rất ít).
   - Gemini API key chỉ cần khi chọn vẽ bằng Gemini API thay cho Google Flow.

## Làm một video
1. Mở **Google Flow** trong Chrome (đã đăng nhập) và mở một project, rồi mở Studio ở cạnh phải. Ô **3. Google Flow**
   chỉ hiện **● Đã kết nối Google Flow** khi Flow tạo ảnh được ngay (thấy ô prompt và nút Tạo); nếu chưa, ô hiện
   **○ Chưa kết nối** kèm lý do.
2. **Kịch bản + giọng đọc**: chọn file giọng: mp3, m4a, wav, ghi âm điện thoại (amr, 3gp), wma, flac, ogg, hoặc cả
   file video (mp4, mov, mkv: extension tự lấy phần tiếng). Định dạng Chrome không tự đọc được sẽ được chuyển đổi
   bằng ffmpeg có sẵn trong extension (chạy trên máy, không gửi đi đâu). Bấm **✕** để xoá file, **Đổi** để thay file khác.
   **Lời thoại** có 2 chế độ:
   - **🎙 Lấy từ giọng** (mặc định): thêm file giọng là extension tự nhận lời kèm thời gian từng chữ, rồi hiện sẵn
     từng dòng `[00:00.0 - 00:01.6] lời…`, mỗi dòng là một cảnh. Sửa chữ thoải mái, giữ phần [thời gian].
     **Không cần key**: mặc định lời được nhận ngay trên máy bằng Whisper (chạy trong Chrome, không gửi giọng đi đâu).
     Lần đầu Chrome tải mô hình khoảng 250 MB từ huggingface.co rồi giữ lại cho các lần sau. Thời gian nhận lời khoảng
     bằng độ dài file giọng (máy mạnh nhanh hơn). Muốn nhanh hơn: ⚙ Cài đặt → Mô hình trên máy “Nhanh, nhẹ”, hoặc dùng
     key ElevenLabs/OpenAI (xong trong vài chục giây). Ngôn ngữ để "Tự nhận" hoặc chọn Tiếng Việt / English.
     **↻ Nhận lời lại** gửi lại file giọng nếu cần.
   - **✍ Tự nhập**: dán kịch bản đúng lời trong file giọng; extension rải lời theo chỗ ngắt nghỉ của giọng (không cần key).
     Cũng có thể tự dán các dòng `[00:00 - 00:02] lời…` để tự đặt thời gian.
   **Nhịp dựng** có 2 kiểu:
   - **〰 Theo ngắt nghỉ** (mặc định): mỗi chỗ người đọc ngừng hơi hoặc hết câu là một cảnh mới. Cảnh quá ngắn
     (dưới 0,8 giây) được gộp với cảnh bên cạnh; cảnh dài hơn mức **tối đa** (kéo thanh, 1,5 đến 8 giây) được tách ở
     chỗ ngắt tốt nhất bên trong.
   - **1 / 1,5 / 2 / 3 giây** (hoặc kéo/gõ 0,5 đến 8 giây): đổi cảnh khoảng mỗi N giây, vẫn chỉ cắt giữa hai chữ, ưu
     tiên chỗ ngắt hơi gần nhất.
   Ở cả hai kiểu, điểm cắt lấy theo khoảng lặng đo được trong chính file âm thanh (không chỉ theo mốc giờ của dịch vụ
   nhận lời), và hình mới hiện ngay trước khi câu tiếp theo cất lên, nên hình và giọng khớp nhau.
   Số cảnh, cũng là số prompt tạo hình, hiện ngay bên cạnh; càng nhiều cảnh càng tốn lượt tạo hình và thời gian.
   Với Anthropic key,
   Claude viết một prompt cho mỗi nhịp (nhịp nhanh: các cảnh của cùng một câu như những cú cắt nhanh của một cảnh: toàn,
   trung, cận). Không có key: prompt là chính lời của nhịp đó, đổi góc máy luân phiên.
3. **Nhân vật**: mỗi nhân vật một dòng: bấm ô ảnh để chọn ảnh mẫu (nền trắng, toàn thân), gõ tên và mô tả ngoại hình
   (tiếng Anh giúp vẽ đúng hơn). **＋ Thêm nhân vật** để thêm, **✕** để xoá, **★** để chọn nhân vật chính (người dẫn
   chuyện). Khi chia cảnh, mỗi cảnh tự được gắn những nhân vật có mặt (Claude chọn, hoặc theo tên được nhắc trong câu);
   ở từng cảnh có các nút tên để bật/tắt. Flow nhận ảnh mẫu của đúng những nhân vật trong cảnh đó.
4. Bấm **▶ Tạo hình + dựng video**. Extension làm hết, không hỏi lại: chia cảnh theo nhịp (nếu chưa làm, hoặc lời/nhịp vừa đổi),
   mở project nếu Flow đang ở trang chủ, chọn **Nano Banana** khung **16:9** (đổi trong Cài đặt), rồi điền prompt,
   bấm Tạo, lấy hình về lần lượt từng cảnh, cuối cùng dựng video. Đừng đóng tab Flow hay thao tác trên đó khi đang chạy.
   Cảnh nào lỗi thì để trống và chạy tiếp; xong thì bấm **Tạo lại hình** ở cảnh đó.
   Kéo thanh **Nghỉ giữa 2 lần tạo hình** (0–60 giây, hoặc gõ số tới 600) để chỉnh thời gian nghỉ, đổi được cả khi đang chạy.
   Trong lúc tạo hình, Chrome hiện thanh “StickStory Studio đang gỡ lỗi trình duyệt này”: đó là cách extension gõ prompt
   và bấm nút → như người thật (Flow bỏ qua cú bấm từ script). **Đừng bấm Huỷ** trên thanh đó; nó tự tắt khi chạy xong.
   Video được lưu vào Downloads/StickStory, dài đúng bằng file giọng (cộng 0,6 giây cuối).
5. Muốn kiểm tra trước khi tạo hình: bấm **Chia cảnh theo nhịp**, rồi **Xem thử khớp giọng**. Cảnh nào đổi
   sớm hoặc muộn: sửa ô **Bắt đầu (giây)** của cảnh đó (bấm vào hình của cảnh để nhảy giọng tới đúng chỗ).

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
- Google Flow **không có API công khai**. Extension điều khiển trang Flow như người dùng (điền prompt, bấm Tạo,
  lấy hình mới xuất hiện). Nếu Google đổi giao diện Flow mà extension không bấm được, báo để cập nhật extension. Việc tạo hình dùng lượt/credit
  trong tài khoản Google của anh; hãy dùng đúng theo điều khoản của Google Flow. Nếu cần ổn định cho số lượng lớn,
  chọn **Gemini API** (có API chính thức).
- Gửi kèm ảnh nhân vật: extension đưa ảnh vào ô tải ảnh của Flow. Nếu Flow của anh không nhận cách này, tắt tuỳ chọn
  trong Cài đặt và thêm nhân vật làm “ingredient” trong project Flow bằng tay.
- Video: H.264 + AAC (Chrome trên Windows/Mac). Nếu máy không mã hoá được AAC, âm thanh dùng Opus.
- Muốn chỉnh tiếp trong CapCut: kéo MP4 + file SRT vào CapCut, hoặc **Tải toàn bộ hình (.zip)**.

## Ô Google Flow báo “Chưa kết nối”?
- Extension tìm tab có chữ “Flow” trong địa chỉ hoặc tiêu đề, trong cùng Chrome (cùng profile) với Studio.
- Sau khi cập nhật extension (bấm ↻ ở `chrome://extensions`), nhấn F5 tab Flow một lần.
