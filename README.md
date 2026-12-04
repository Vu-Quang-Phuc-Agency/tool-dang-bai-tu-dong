# Threads Studio — QPhucTeam

Tool soạn, duyệt, đăng và theo dõi bài tuyển creator CapCut lên **Threads**, **Facebook Page**,
**YouTube** và **TikTok** (video vào hộp thư nháp). Repo gốc vẫn chạy được bằng `Mo_Tool.bat`;
ngoài ra được đóng gói thành 3 dạng cho QPhucTeam:

| Package | Tên | Dùng khi |
| --- | --- | --- |
| npm | `@qphucteam/threads-studio` | chạy bằng `npx`, máy đã có Node + Python |
| Container | `qphucteam/threads-studio` | chạy bằng Docker, không cần cài Python |
| Maven | `com.qphucteam:threads-studio` | chạy bằng `java -jar` hoặc dùng trong hệ Java |

Cả 3 đều dùng chung mã nguồn trong `tool/` và file caption `02_Caption_tuyen_creator.md`.
Dữ liệu (bài viết, token, ảnh/video) nằm ngoài package, trong thư mục dữ liệu riêng.

## Chạy nhanh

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
| YouTube | `youtube_client_secret.json`, rồi chạy `--auth youtube` (npm/Maven) hoặc `python yt_auth.py` |
| TikTok | `tiktok_client_key.txt`, `tiktok_client_secret.txt`, rồi chạy `--auth tiktok` hoặc `python tiktok_auth.py` |

YouTube/TikTok cần video trong `kho_video/`; TikTok đưa video vào hộp thư nháp để đăng trong app.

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
tool/                    mã nguồn Python (Flask, Threads/Facebook/YouTube/TikTok, caption generator)
packages/npm/            launcher Node, tự đóng gói app khi npm pack
packages/container/      Dockerfile + docker-compose (app + scheduler)
packages/maven/          pom.xml + Java launcher đóng gói app trong jar
.github/workflows/       CI publish npm / container / maven
```
