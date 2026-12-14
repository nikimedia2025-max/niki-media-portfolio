# Template dựng video

Máy dựng video từ kịch bản, kèm bộ kiểm lỗi. Không có phong cách, dịch vụ hay key nào: khi cài, Claude phỏng vấn bạn và dựng theo quy trình của bạn.

**Cài:** giải nén → mở thư mục bằng Claude Code → gõ **bắt đầu**.

**Cần có:** Python 3.10+, Node.js 22+, ffmpeg, Chrome. Mới thử trên macOS.

**Máy dựng làm gì:** kịch bản → ghép giọng của bạn và đo mốc từng chữ → cảnh chạy theo lời → tự kiểm lỗi → render → ghép nhạc, tiếng động, phụ đề → đo lại file cuối.

| Chỗ | Là gì |
|---|---|
| `setup/interview.json` | câu hỏi phỏng vấn, sửa được |
| `channel/` | quy trình, luật, phong cách của bạn (sinh khi cài) |
| `pipeline/` | máy dựng và bộ kiểm |
| `docs/luat-khong-loi.md` | luật dựng không lỗi |
| `episodes/`, `music/`, `sfx/` | tập, nhạc, tiếng động của bạn |

**Phần mềm kèm hoặc gọi tới:** GSAP (giấy phép "no charge" của GreenSock), HyperFrames (tải qua npx), faster-whisper (MIT, chạy trên máy). Kiểm giấy phép trước khi dùng thương mại.
