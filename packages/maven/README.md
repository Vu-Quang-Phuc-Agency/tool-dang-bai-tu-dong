# Maven — com.qphucteam:threads-studio

Jar tự chạy: bên trong chứa mã nguồn Python, caption và một launcher Java. Khi chạy, launcher
giải nén app vào `~/.qphucteam/threads-studio/app`, tạo venv (Flask + Pillow) và mở web app.

## Yêu cầu

- Java 17+
- Python 3.10+ (có `venv` + `pip`) trên máy chạy jar
- Maven 3.9+ để build

## Build

Từ thư mục `packages/maven`:

```bash
mvn package
java -jar target/threads-studio.jar
```

Mở http://127.0.0.1:5050. Tùy chọn: `--port 5051`, `--data-dir <path>`, `--auth youtube|tiktok`,
`--no-browser`, `--force-install`, `-v`, `-h`.

Cấp quyền đăng video (chạy một lần, sau khi đặt file client secret trong thư mục dữ liệu):

```bash
java -jar target/threads-studio.jar --auth youtube
java -jar target/threads-studio.jar --auth tiktok
```

## Dữ liệu

Mặc định:

- App giải nén: `~/.qphucteam/threads-studio/app`
- Dữ liệu: `~/.qphucteam/threads-studio/data` (`data.db`, `token.txt`, `imgbb_key.txt`,
  `fb_page_id.txt`, `fb_token.txt`, `youtube_client_secret.json`, `youtube_token.json`,
  `tiktok_client_key.txt`, `tiktok_client_secret.txt`, `tiktok_token.json`,
  `kho_anh/`, `kho_video/`, `venv/`, `run_log.txt`)

Đổi bằng biến môi trường `THREADS_STUDIO_HOME` (toàn bộ) hoặc `THREADS_STUDIO_DATA_DIR` (chỉ dữ liệu),
hoặc `--data-dir`.

## Cài như dependency

```bash
mvn install
```

Dùng trong project khác (chỉ để lấy jar kèm launcher):

```xml
<dependency>
  <groupId>com.qphucteam</groupId>
  <artifactId>threads-studio</artifactId>
  <version>1.0.0</version>
</dependency>
```

## Publish lên GitHub Packages

Thêm `~/.m2/settings.xml`:

```xml
<settings>
  <servers>
    <server>
      <id>github</id>
      <username>GITHUB_USERNAME</username>
      <password>GITHUB_TOKEN</password>
    </server>
  </servers>
</settings>
```

Rồi chạy:

```bash
mvn deploy
```

Artifact: `com.qphucteam:threads-studio:1.0.0` tại
`https://maven.pkg.github.com/Vu-Quang-Phuc-Agency/tool-dang-bai-tu-dong`.
