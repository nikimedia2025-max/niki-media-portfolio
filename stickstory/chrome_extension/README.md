# StickStory Studio — extension Google Chrome

Kịch bản → Claude chia cảnh → **Google Flow vẽ hình** (tự điền prompt, tự bấm Tạo, tự tải hình về) →
**giọng đọc AI có giấy phép** (ElevenLabs hoặc OpenAI) → **tự dựng video MP4** có hiệu ứng.

## Cài đặt (2 phút)
1. Giải nén `stickstory-extension.zip` ra một thư mục (ví dụ `Documents/StickStory`).
2. Mở Chrome, vào `chrome://extensions`, bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** và chọn thư mục vừa giải nén.
4. Ghim icon StickStory lên thanh công cụ, bấm vào để mở **StickStory Studio**.
5. Bấm **Cài đặt & API key**, điền:
   - Anthropic API key (Claude viết và chia cảnh) — console.anthropic.com.
   - ElevenLabs API key, bấm **Tải danh sách** và chọn giọng. Model `eleven_flash_v2_5` hoặc `eleven_v3` đọc được tiếng Việt.
     (Hoặc chọn OpenAI TTS và điền OpenAI key.)
   - Gemini API key chỉ cần khi chọn vẽ bằng Gemini API thay cho Google Flow.

## Làm một video
1. **Nhân vật**: tải 1 ảnh mẫu (nền trắng, toàn thân), đặt tên, mô tả ngoại hình.
2. **Nội dung**: dán kịch bản (mỗi đoạn ý cách một dòng trống) hoặc chọn “Chỉ có ý tưởng”. Bấm **Claude chia cảnh**.
   Có thể nhập thẳng file storyboard `.json`/`.zip` tải từ bản web StickStory.
3. **Google Flow**: bấm **Mở Google Flow**, đăng nhập, mở một project, chọn chế độ **tạo hình ảnh**, khung **16:9**.
   Quay lại Studio bấm **Kiểm tra**. Nếu báo chưa thấy ô nhập: bấm **Dạy vị trí**, rồi trên tab Flow bấm vào ô prompt
   và nút Tạo (chỉ làm một lần).
4. Bấm **▶ Làm tất cả**. Studio đọc giọng từng câu, gửi từng prompt sang Flow (giữ tab Flow mở, đừng thao tác trên
   tab đó khi đang chạy), tải hình về, rồi dựng video. File được lưu vào thư mục Downloads/StickStory.
5. Cảnh nào chưa ưng: sửa mô tả hình rồi **Tạo lại hình**, sửa lời rồi **Đọc lại**, hoặc **Ảnh của tôi** để dùng
   ảnh anh tự tải từ Flow. Bấm **Chỉ dựng video** để dựng lại.

## Hiệu ứng tự động (theo video mẫu)
- Mỗi câu một hình (~3,6 giây), cắt cứng, độ dài cảnh khớp đúng giọng đọc.
- Ngắt 0,42 giây giữa các câu, 0,92 giây khi hết một ý.
- Zoom chậm vào / kéo ra / lia ngang / lia lên / rung khi hoảng loạn, do Claude chọn theo nội dung cảnh.
- Nhãn chữ (số liệu, tên, năm) bật lên ở giữa phía trên.
- Tuỳ chọn: phụ đề gắn vào video, nhạc nền tự nhỏ lại khi có giọng nói.

## Lưu ý
- Google Flow **không có API công khai**. Extension điều khiển trang Flow như người dùng (điền prompt, bấm Tạo,
  lấy hình mới xuất hiện). Nếu Google đổi giao diện Flow, dùng **Dạy vị trí** lại. Việc tạo hình dùng lượt/credit
  trong tài khoản Google của anh; hãy dùng đúng theo điều khoản của Google Flow. Nếu cần ổn định cho số lượng lớn,
  chọn **Gemini API** (cùng họ mô hình vẽ của Google, có API chính thức).
- Gửi kèm ảnh nhân vật: extension đưa ảnh vào ô tải ảnh của Flow. Nếu Flow của anh không nhận cách này, tắt tuỳ chọn
  trong Cài đặt và thêm nhân vật làm “ingredient” trong project Flow bằng tay.
- Video: H.264 + AAC (Chrome trên Windows/Mac). Nếu máy không mã hoá được AAC, âm thanh dùng Opus.
- Muốn project CapCut chỉnh tiếp: bấm **Tải toàn bộ hình + giọng (.zip)** rồi dùng tool StickStory trên máy tính,
  hoặc kéo MP4 + SRT vào CapCut.
