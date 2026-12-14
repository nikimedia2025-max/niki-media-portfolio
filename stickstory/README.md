# StickStory — xưởng làm video hoạt hình người que bằng AI

Đưa vào **1 nhân vật cố định** + **kịch bản** (hoặc chỉ một ý tưởng). Tool tự:

1. **Viết kịch bản** theo lối kể của kênh mẫu (Claude) — hoặc giữ nguyên kịch bản của bạn.
2. **Chia cảnh (storyboard)**: mỗi câu / nửa câu một hình (~3,6 giây), chọn loại cảnh, nhãn chữ, chuyển động.
3. **Đọc giọng AI** từng câu (Edge TTS miễn phí, ElevenLabs hoặc OpenAI) → đo độ dài từng câu để cắt hình khớp lời.
4. **Vẽ hình AI** với ảnh mẫu nhân vật gửi kèm mỗi lần, để nhân vật luôn giống nhau (Gemini hoặc OpenAI).
5. **Dựng video** bằng ffmpeg: cắt cứng, zoom/pan chậm, rung khi hoảng loạn, nhãn chữ bật lên, ngắt nghỉ đúng nhịp → `final.mp4`.
6. **Tạo project CapCut** (ảnh, keyframe chuyển động, giọng đọc, nhãn, phụ đề trên các track riêng) để bạn mở ra chỉnh tiếp.

## Phong cách đã phân tích từ video mẫu

Đo trên video mẫu (19 phút 23 giây, 1080p, 24 fps) bằng ffmpeg:

| Yếu tố | Đo được | Tool áp dụng |
|---|---|---|
| Số cảnh | 305 cảnh / 1163 giây | 1 hình cho mỗi câu hoặc nửa câu |
| Độ dài cảnh | trung bình 3,8 s, trung vị 3,6 s (1,2 – 16 s) | mục tiêu 3,6 s, tối đa ~8 s |
| Chuyển cảnh | cắt cứng, không hiệu ứng chuyển | `cut` |
| Chuyển động trong cảnh | ảnh tĩnh nhưng luôn zoom chậm vào ~5–8 %, đôi khi pan; cảnh hoảng loạn có rung | push_in / pull_out / pan / hold / shake |
| Ngắt nghỉ giọng đọc | ~0,4–0,5 s giữa các câu; ~0,9–1,0 s khi hết một ý (khoảng 30–40 s một lần) | 0,42 s / 0,92 s |
| Nhãn chữ | ô nhỏ chữ IN HOA ở giữa phía trên cho số liệu, tên người, mốc thời gian, hiện sau ~0,3 s | `label` |
| Nhân vật dẫn | người que đứng trên nền trắng trơn, phản ứng (suy nghĩ, cười, ngạc nhiên) xen giữa các cảnh | loại cảnh `narrator` |
| Hình | hoạt hình vẽ tay 2D, viền đen dày, màu phẳng, trời pastel, mây có viền, người que đầu tròn to | `ART_STYLE` trong `stickstory/style.py` |
| Cách kể | mở bằng một nghịch lý gây tò mò (165 triệu năm của khủng long so với vài nghìn năm của con người) → câu trả lời hiển nhiên và vì sao nó sai → từng "manh mối" (nhà khoa học, thí nghiệm, con số) → cú twist (thiên thạch) → lời giải → kết bằng suy ngẫm | `STORY_RULES` |

Mọi con số nằm trong `stickstory/style.py` và đổi được trong `config.toml` mục `[style]`.

## Bản extension Chrome và bản web

- `chrome_extension/`: extension Chrome StickStory Studio, vẽ hình bằng Google Flow, giọng ElevenLabs/OpenAI, tự dựng MP4. Xem `chrome_extension/README.md`.
- `web_artifact/`: bản web chạy trong Claude (Claude vẽ hình vector, xem thử có giọng, xuất MP4 không tiếng).

## Cài đặt (một lần)

1. Cài **Python 3.11+** (python.org, tick "Add to PATH") và **ffmpeg**
   (Windows: mở PowerShell gõ `winget install Gyan.FFmpeg`; Mac: `brew install ffmpeg`).
2. Lấy API key và dán vào file `.env` (copy từ `.env.example`):
   - `ANTHROPIC_API_KEY` — Claude viết kịch bản & storyboard (console.anthropic.com).
   - `GEMINI_API_KEY` — vẽ hình bằng Gemini (aistudio.google.com) **hoặc** `OPENAI_API_KEY` nếu dùng OpenAI.
   - `ELEVENLABS_API_KEY` — chỉ khi dùng giọng ElevenLabs. Edge TTS miễn phí, không cần key.
3. Windows: bấm đúp `chay_windows.bat`. Mac: bấm đúp `chay_mac.command`.
   Lần đầu nó tự cài thư viện, sau đó mở trình duyệt tại http://127.0.0.1:7860.

## Cách dùng

### Giao diện web
1. **Nhân vật**: chọn nhân vật có sẵn hoặc "Thêm nhân vật mới": tên, mô tả ngoại hình, tính cách, 1–4 ảnh mẫu
   (nền trắng, toàn thân, nhiều góc/biểu cảm càng tốt).
2. **Nội dung**: "Tôi có kịch bản" (dán vào, mỗi đoạn ý cách một dòng trống) hoặc "Chỉ có ý tưởng" (AI viết hết).
3. Chọn AI vẽ hình, giọng đọc → **Bắt đầu**.
4. Nếu bật "duyệt storyboard": xem bảng cảnh, sửa nếu muốn → **Duyệt xong**. Tool vẽ hình, đọc, dựng.
5. Xem video ngay trên trang, tải MP4 / SRT / WAV. Project CapCut xuất hiện trong danh sách project của CapCut.

### Dòng lệnh
```bash
python -m stickstory make khung-long --character characters/narrator --topic "Vì sao khủng long không thông minh?" --minutes 10
```
```bash
python -m stickstory plan khung-long --character characters/narrator --script kich_ban.txt
```
```bash
python -m stickstory make khung-long
```
(`plan` dừng sau storyboard để bạn sửa `projects/khung-long/storyboard.json`; `make` chạy tiếp phần còn lại.)

Thử miễn phí, không cần key (storyboard mẫu + hình tạm + không tiếng):
```bash
python -m stickstory make thu --character characters/narrator --storyboard examples/demo_storyboard.json --image-provider placeholder --voice-provider silent
```

### Sửa một cảnh
Mọi thứ nằm trong `projects/<tên>/`. Muốn vẽ lại hình cảnh 12: xoá `images/shot_012.png` rồi chạy `make` lại.
Muốn đọc lại câu 12: xoá `voice/shot_012.wav`. Chỉ phần bị xoá được làm lại, phần khác giữ nguyên (không tốn tiền API lại).

## Về CapCut

CapCut **không có API** để phần mềm khác điều khiển việc dựng. Tool làm 2 việc:

- Luôn xuất `output/final.mp4` + `subtitles.srt` + `narration.wav` — kéo vào CapCut là dùng được
  (CapCut: Văn bản → Nhập phụ đề → chọn file .srt).
- Ghi thêm **project nháp CapCut** thẳng vào thư mục nháp của CapCut
  (Windows: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft`,
  Mac: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft`). Mở CapCut là thấy project, có sẵn các track:
  hình (kèm keyframe zoom/pan), giọng đọc, nhãn, phụ đề. Nếu thư mục ở chỗ khác, điền `drafts_dir` trong `config.toml`.

**Lưu ý:** định dạng project CapCut không công khai (tool dùng thư viện mã nguồn mở pyJianYingDraft). Một số bản
CapCut mới có thể mã hoá hoặc không đọc project này. Khi đó dùng `final.mp4` + `.srt`. Chạy tool trên **cùng máy** với
CapCut, vì project trỏ tới đường dẫn file trên máy.

## Chi phí ước tính cho 1 video 10 phút (~165 cảnh)
- Claude (viết + storyboard): vài chục nghìn token, khoảng 1 USD.
- Hình: 165 hình × giá mỗi hình của Gemini/OpenAI (xem bảng giá của họ). Hình được tái dùng khi cảnh lặp lại.
- Giọng: Edge TTS miễn phí; ElevenLabs tính theo ký tự.

## Cấu trúc
```
stickstory/
  stickstory/style.py     số đo phong cách + mô tả nét vẽ + luật kể chuyện
  stickstory/writer.py    Claude: viết kịch bản, chia cảnh (JSON có schema)
  stickstory/voice.py     giọng AI, mỗi câu một file, cắt khoảng lặng đầu/cuối
  stickstory/images.py    vẽ hình AI kèm ảnh mẫu nhân vật (Gemini / OpenAI / hình tạm)
  stickstory/render.py    dựng bằng ffmpeg: timeline theo giọng, zoom/pan/rung, nhãn, phụ đề, nhạc nền
  stickstory/capcut.py    xuất project nháp CapCut
  stickstory/web.py       giao diện web
  characters/narrator/    nhân vật mẫu (thay bằng nhân vật của bạn)
  projects/<tên>/         script.txt, storyboard.json, images/, voice/, output/
```
