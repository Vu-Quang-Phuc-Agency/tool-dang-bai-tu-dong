# Threads Studio — QPhucTeam

Tool soạn, duyệt, đăng và theo dõi bài tuyển creator CapCut lên **Threads**, **Facebook Page**,
**YouTube** và **TikTok** (video vào hộp thư nháp). Bản Node.js trong `node/` còn mở rộng đăng lên
**Instagram**, **X (Twitter)**, **LinkedIn**, **Pinterest**, **Telegram**, **Discord**, **Mastodon**,
**Bluesky** và **webhook** tổng quát (n8n/Make/Zapier) — 13 nền tảng. Repo gốc vẫn chạy được bằng
`Mo_Tool.bat`; ngoài ra có bản Node.js chạy web nội bộ và 3 dạng đóng gói cho QPhucTeam:

| Bản | Tên / thư mục | Dùng khi |
| --- | --- | --- |
| Node.js | `node/` | chạy web nội bộ bằng `npm start`, không cần Python |
| npm | `@qphucteam/threads-studio` | chạy bằng `npx`, máy đã có Node + Python |
| Container | `qphucteam/threads-studio` | chạy bằng Docker, không cần cài Python |
| Maven | `com.qphucteam:threads-studio` | chạy bằng `java -jar` hoặc dùng trong hệ Java |

Ba package npm/Container/Maven dùng chung mã nguồn trong `tool/`. Bản Node.js trong `node/` là bản
viết lại toàn bộ backend, dùng chung giao diện và schema `data.db` với bản Python. Tất cả dùng chung
file caption `02_Caption_tuyen_creator.md`. Dữ liệu (bài viết, token, ảnh/video) nằm ngoài mã nguồn,
trong thư mục dữ liệu riêng.

## Chạy nhanh

### Node.js (web nội bộ)

```bash
cd node
npm install
npm start
```

Mở http://127.0.0.1:5050. Không cần Python; dùng chung schema `data.db` với bản Python (dữ liệu mặc
định ở `data/`, đổi bằng `--data-dir`). Chạy trong LAN:

```bash
npm start -- --host 0.0.0.0
```

Lịch tự đăng: `npm run scheduler` (một lần) hoặc `npm run scheduler:loop` (liên tục).
Bản Node đăng được 13 nền tảng; cấp quyền từng kênh bằng `node cli.js --auth <kênh>`.
Chi tiết: [node/README.md](node/README.md)

### npm

```bash
npx @qphucteam/threads-studio
```

Lần đầu tự tạo venv và cài Flask + Pillow. Dữ liệu mặc định ở `~/.qphucteam/threads-studio/`.
Chi tiết: [packages/npm/README.md](packages/npm/README.md)

### Docker

```bash
cd packages/container
docker compose up -d --build
```

Mở http://127.0.0.1:5050. Bật thêm lịch tự đăng mỗi 12 phút:

```bash
docker compose --profile scheduler up -d --build
```

Chi tiết: [packages/container/README.md](packages/container/README.md)

### Maven

```bash
cd packages/maven
mvn package
java -jar target/threads-studio.jar
```

Chi tiết: [packages/maven/README.md](packages/maven/README.md)

## Cấu hình

Dán token Threads vào `token.txt` trong thư mục dữ liệu (dòng bắt đầu bằng `#` bị bỏ qua). Muốn tự
đăng ảnh qua ImgBB thì thêm key vào `imgbb_key.txt`. Với Docker, các file nằm trong volume `/data`.

Kênh khác, cùng thư mục dữ liệu:

| Kênh | File / bước cấp quyền |
| --- | --- |
| Facebook Page | `fb_page_id.txt`, `fb_token.txt` |
| Instagram | `ig_user_id.txt`, `ig_token.txt` (hoặc dùng `fb_token.txt` + Page ID) — bản Node |
| X (Twitter) | `x_client_id.txt` (+ `x_client_secret.txt`), chạy `node cli.js --auth x` — bản Node |
| LinkedIn | `linkedin_client_id.txt`, `linkedin_client_secret.txt`, chạy `node cli.js --auth linkedin` — bản Node |
| Pinterest | `pinterest_client_id.txt`, `pinterest_client_secret.txt`, chạy `node cli.js --auth pinterest` — bản Node |
| Telegram | `telegram_bot_token.txt`, `telegram_chat_id.txt` — bản Node |
| Discord | `discord_webhook_url.txt` — bản Node |
| Mastodon | `mastodon_instance.txt`, `mastodon_token.txt` — bản Node |
| Bluesky | `bluesky_handle.txt`, `bluesky_app_password.txt` — bản Node |
| Webhook | `webhook_url.txt`, tùy chọn `webhook_secret.txt` — bản Node |
| YouTube | `youtube_client_secret.json`, rồi chạy `node cli.js --auth youtube` (bản Node) / `--auth youtube` (npm/Maven) / `python yt_auth.py` |
| TikTok | `tiktok_client_key.txt`, `tiktok_client_secret.txt`, rồi chạy `node cli.js --auth tiktok` (bản Node) / `--auth tiktok` / `python tiktok_auth.py` |

YouTube/TikTok cần video trong `kho_video/`; Instagram cần ảnh hoặc video; Pinterest cần ảnh.
TikTok đưa video vào hộp thư nháp để đăng trong app. Bản Python/npm/Docker/Maven vẫn chỉ đăng
Threads, Facebook, YouTube, TikTok; các kênh còn lại là của bản Node.

Bản Node có thể nhập toàn bộ cấu hình trên vào tab **Kênh** của giao diện (ô bí mật để trống nếu
không đổi, có nút xoá cấu hình từng kênh); không cần sửa file bằng tay. Mỗi kênh còn có thể lưu
nhiều tài khoản riêng và chọn tài khoản khi soạn/sửa bài; **Mặc định (file chung)** dùng cấu hình file.

Biến môi trường chung:

| Biến | Ý nghĩa |
| --- | --- |
| `HOST` | Địa chỉ bind, mặc định `127.0.0.1` (Docker dùng `0.0.0.0`) |
| `PORT` | Cổng web, mặc định `5050` |
| `THREADS_STUDIO_DATA_DIR` | Thư mục chứa `data.db`, token, `kho_anh/`, `kho_video/`... |
| `THREADS_STUDIO_CAPTION_FILE` | Đường dẫn `02_Caption_tuyen_creator.md` |
| `THREADS_STUDIO_HOME` | (Maven) thư mục gốc chứa `app/` + `data/` |
| `MAX_UPLOAD_MB` | Giới hạn upload, mặc định 4096 MB |
| `YOUTUBE_PRIVACY` | `public` (mặc định), `unlisted`, `private` |
| `FB_PAGE_ID`, `FB_TOKEN` | Thay cho file Facebook |
| `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` | Thay cho file TikTok |
| `X_*`, `LINKEDIN_*`, `PINTEREST_*`, `TELEGRAM_*`, `DISCORD_*`, `MASTODON_*`, `BLUESKY_*`, `WEBHOOK_*` | Biến môi trường của các kênh mở rộng — xem [node/README.md](node/README.md) |

## Build & publish

Workflow [.github/workflows/packages.yml](.github/workflows/packages.yml) chạy khi push tag `v*`
hoặc bấm tay. Secrets cần đặt trong repo settings:

| Secret | Dùng cho |
| --- | --- |
| `NPM_TOKEN` | publish npm (scope `@qphucteam` phải tồn tại trên npm) |
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | push `qphucteam/threads-studio` lên Docker Hub |
| `GITHUB_TOKEN` | tự có, dùng push GHCR + Maven GitHub Packages |

GHCR luôn được push tại `ghcr.io/<owner>/threads-studio`. Maven deploy lên GitHub Packages của
repo này với artifact `com.qphucteam:threads-studio`.

## Cấu trúc

```
node/                    bản Node.js (Express + node-sqlite3-wasm + sharp), web nội bộ
tool/                    mã nguồn Python (Flask, Threads/Facebook/YouTube/TikTok, caption generator)
packages/npm/            launcher Node, tự đóng gói app khi npm pack
packages/container/      Dockerfile + docker-compose (app + scheduler)
packages/maven/          pom.xml + Java launcher đóng gói app trong jar
.github/workflows/       CI publish npm / container / maven
data/                    dữ liệu mặc định của bản Node.js (data.db, token, kho ảnh/video)
```
