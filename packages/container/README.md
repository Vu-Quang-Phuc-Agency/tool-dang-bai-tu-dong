# Container — qphucteam/threads-studio

Image chạy Threads Studio (Flask + Threads, Facebook Page, YouTube, TikTok). Dữ liệu nằm trong
volume `/data`, tách khỏi image.

## Yêu cầu

- Docker 24+ (Docker Desktop trên Windows/macOS hoặc Docker Engine trên Linux)

## Chạy nhanh

Từ thư mục `packages/container`:

```bash
docker compose up -d --build
```

Mở http://127.0.0.1:5050. Lần đầu tạo file cấu hình trong volume:

```bash
docker compose exec app sh -c 'printf "# token Threads\nDAN_TOKEN_VAO_DAY\n" > /data/token.txt'
docker compose exec app sh -c 'printf "IMGBB_KEY\n" > /data/imgbb_key.txt'
docker compose restart app
```

Kênh khác (file nằm trong `/data`, có thể chép từ máy vào volume):

- Facebook: `fb_page_id.txt`, `fb_token.txt`
- YouTube: `youtube_client_secret.json` rồi cấp quyền:
  ```bash
  docker compose run --rm -p 8765:8765 app python /app/tool/yt_auth.py --no-browser
  ```
  Mở URL in ra trên máy host để callback về cổng 8765.
- TikTok: `tiktok_client_key.txt`, `tiktok_client_secret.txt` rồi cấp quyền:
  ```bash
  docker compose run --rm app python /app/tool/tiktok_auth.py --manual
  ```
  Dán URL callback vào terminal. Token lưu vào `/data/tiktok_token.json`.

Hoặc dùng image đã publish:

```bash
docker run -d --name threads-studio -p 5050:5050 -v threads-data:/data qphucteam/threads-studio:latest
```

## Lịch tự đăng (tùy chọn)

Service `scheduler` chạy `post_scheduled.py` mỗi 12 phút, dùng chung volume dữ liệu:

```bash
docker compose --profile scheduler up -d --build
```

Tắt:

```bash
docker compose --profile scheduler down
```

## Dữ liệu

Volume `threads-data` chứa:

- `data.db`, `token.txt`, `imgbb_key.txt`
- `fb_page_id.txt`, `fb_token.txt`
- `youtube_client_secret.json`, `youtube_token.json`
- `tiktok_client_key.txt`, `tiktok_client_secret.txt`, `tiktok_token.json`
- `kho_anh/` (ảnh), `kho_video/` (video)
- `run_log.txt` (log tự đăng)

Sao lưu:

```bash
docker run --rm -v qphucteam-threads-studio_threads-data:/data -v %cd%:/backup alpine tar czf /backup/threads-data.tar.gz -C /data .
```

(Linux/macOS đổi `%cd%` thành `$(pwd)`.)

## Build & publish thủ công

Từ thư mục gốc repo:

```bash
docker build -f packages/container/Dockerfile -t qphucteam/threads-studio:latest .
docker push qphucteam/threads-studio:latest
```

Biến môi trường hữu ích: `HOST`, `PORT`, `THREADS_STUDIO_DATA_DIR`,
`THREADS_STUDIO_CAPTION_FILE`, `MAX_UPLOAD_MB` (mặc định 4096), `YOUTUBE_PRIVACY`
(`public`/`unlisted`/`private`), `FB_PAGE_ID`, `FB_TOKEN`, `TIKTOK_CLIENT_KEY`,
`TIKTOK_CLIENT_SECRET`.
