# @qphucteam/threads-studio

Chạy Threads Studio bằng Node/npx: soạn, duyệt, đăng và theo dõi bài Threads, Facebook Page,
YouTube và TikTok (video vào hộp thư nháp). Package này chỉ là launcher; mã nguồn Python được
đóng gói kèm trong `app/` khi `npm pack`/`npm publish`.

## Yêu cầu

- Node.js 18+
- Python 3.10+ (có `venv` và `pip`). Lần đầu chạy, launcher tự tạo venv trong thư mục dữ liệu và
  cài Flask + Pillow.

## Chạy

```bash
npx @qphucteam/threads-studio
```

Hoặc cài toàn cục:

```bash
npm i -g @qphucteam/threads-studio
threads-studio --port 5050
```

Mở http://127.0.0.1:5050. Lần đầu cần dán token Threads vào:

```
~/.qphucteam/threads-studio/token.txt
```

(dòng đầu là token, dòng bắt đầu bằng `#` bị bỏ qua). Nếu dùng ImgBB thì thêm key vào
`~/.qphucteam/threads-studio/imgbb_key.txt`.

Cấu hình thêm cho kênh khác (đặt trong cùng thư mục dữ liệu):

- Facebook: `fb_page_id.txt`, `fb_token.txt`
- YouTube: `youtube_client_secret.json`, sau đó chạy `npx @qphucteam/threads-studio --auth youtube`
- TikTok: `tiktok_client_key.txt`, `tiktok_client_secret.txt`, sau đó chạy
  `npx @qphucteam/threads-studio --auth tiktok` (thêm `--manual` sau `--auth tiktok` nếu cần dán URL)

## Tùy chọn

| Tùy chọn | Mô tả |
| --- | --- |
| `--port <số>` | Cổng web, mặc định 5050 |
| `--data-dir <path>` | Thư mục dữ liệu, mặc định `~/.qphucteam/threads-studio` |
| `--auth <youtube\|tiktok>` | Cấp quyền đăng video, chạy trước khi đăng |
| `--manual` | (TikTok) dán URL callback thủ công |
| `--no-browser` | Không tự mở trình duyệt |
| `--force-install` | Cài lại Flask/Pillow vào venv |
| `-v, --version` | In phiên bản |
| `-h, --help` | Trợ giúp |

Biến môi trường: `PORT`, `HOST`, `PYTHON`, `THREADS_STUDIO_DATA_DIR`, `THREADS_STUDIO_CAPTION_FILE`,
`MAX_UPLOAD_MB`, `YOUTUBE_PRIVACY`, `FB_PAGE_ID`, `FB_TOKEN`, `TIKTOK_CLIENT_KEY`,
`TIKTOK_CLIENT_SECRET`.

## Dữ liệu

Tất cả dữ liệu nằm trong `--data-dir` (mặc định `~/.qphucteam/threads-studio`):

- `data.db` — bài viết, hàng chờ, kênh đăng, số liệu
- `token.txt`, `imgbb_key.txt` — thông tin đăng Threads và nơi lưu ảnh tạm
- `fb_page_id.txt`, `fb_token.txt` — Facebook Page
- `youtube_client_secret.json`, `youtube_token.json` — YouTube
- `tiktok_client_key.txt`, `tiktok_client_secret.txt`, `tiktok_token.json` — TikTok
- `kho_anh/`, `kho_video/` — kho ảnh và video
- `venv/` — môi trường Python tự tạo
- `run_log.txt` — log của lịch tự đăng (khi chạy `post_scheduled.py`)

Sao lưu cả thư mục này để giữ dữ liệu.

## Đóng gói / publish

```bash
cd packages/npm
npm pack --dry-run     # xem file sẽ đóng gói
npm publish            # cần đăng nhập npm với quyền của scope @qphucteam
```

`prepack` tự copy `tool/` + `02_Caption_tuyen_creator.md` vào `app/`. Không có dữ liệu nhạy cảm
(token, key, client secret, data.db, kho ảnh/video) trong package.
