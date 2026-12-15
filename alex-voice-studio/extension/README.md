# Alex AI Voice Studio: browser extension

A Chrome extension (Manifest V3) that sends text from any web page to the **Alex AI Voice Studio**
running on your Mac and plays back the narration. It works in Chrome, Edge, Brave, Arc and other
Chromium browsers (version 116 or newer).

The extension does **not** run the AI model itself; browsers cannot run MLX. Every generation
happens in the local studio (`./start.sh`), and the extension only talks to `127.0.0.1` / `localhost`.
No data leaves your Mac.

## Tiếng Việt: cài đặt

1. Chạy Studio trên Mac: `./start.sh`.
2. Mở `chrome://extensions`, bật **Developer mode** (góc phải trên).
3. Bấm **Load unpacked** rồi chọn thư mục `alex-voice-studio/extension`.
4. Ghim biểu tượng Alex lên thanh công cụ.

Cách dùng:
- Bôi đen chữ trên trang web, **chuột phải → Narrate "…" with Alex**, hoặc nhấn **⌥⇧A** (Option+Shift+A).
- **Chuột phải vào trang → Narrate this page with Alex**: tự lấy nội dung bài viết (bỏ menu, chân trang).
- **Quick preview**: đọc thử vài câu đầu, được ưu tiên lên đầu hàng đợi.
- Khi xong, audio tự phát (có thể tắt trong Settings), kèm thông báo với nút **Play** / **Download**.
- Popup có: chọn giọng, model, định dạng, tốc độ; hàng đợi có tiến độ và nút Pause/Resume/Cancel/Retry; danh sách bài đã đọc gần đây.

## Install

1. Start the studio on your Mac: `./start.sh`.
2. Open `chrome://extensions` (or `edge://extensions`) and turn on **Developer mode**.
3. Click **Load unpacked** and select `alex-voice-studio/extension`.

To make a zip (for example, to load it on another Mac), run `./extension/package.sh`.

## Features

| Where | What |
|---|---|
| Right-click a selection | *Narrate “…” with Alex*, *Quick preview with Alex* |
| Right-click a page | *Narrate this page with Alex* (extracts the article and skips navigation and footers) |
| Keyboard | **⌥⇧A** narrates the current selection (change it at `chrome://extensions/shortcuts`) |
| Toolbar popup | Script box with word count and duration estimate; voice, model, format and speed; Narrate / Quick preview; live queue with pause, resume, cancel and retry; recent narrations with play, download and SRT; open the full studio |
| Background | A progress badge on the icon; a notification when the narration is ready, with Play and Download; playback continues after the popup closes (offscreen audio document) |

Settings (in the popup): studio address (only `127.0.0.1` / `localhost` are accepted), auto-play,
SRT subtitles.

## Permissions and why they are needed

| Permission | Purpose |
|---|---|
| `host_permissions: 127.0.0.1, localhost` | Talk to the local studio. No other host is reachable. |
| `contextMenus` (+ the `commands` manifest key) | Right-click entries and the keyboard shortcut |
| `activeTab`, `scripting` | Read the selection or article text of the tab you act on, only when you ask |
| `storage` | Your preferences, draft text and the jobs being watched |
| `notifications` | “Narration ready” |
| `offscreen` | Play audio after the popup closes |
| `downloads` | Save the narration file |
| `alarms` | Check job progress when the service worker wakes up |

## Limits

- Browser-internal pages (`chrome://…`) and the Chrome Web Store cannot be read by any extension.
- When a page loads its text inside a cross-origin iframe, you need to select the text yourself.
