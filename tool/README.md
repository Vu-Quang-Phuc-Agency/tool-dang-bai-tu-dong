# Threads Studio

Web app chạy trên máy để soạn, duyệt, đăng và theo dõi bài tuyển creator CapCut lên **Threads**,
**Facebook Page**, **YouTube** và **TikTok** (video vào hộp thư nháp).

## Mở tool

Bấm đúp **`Mo_Tool.bat`** ở thư mục `D:\Threads Tuyển Creator CapCut`. Tool tự mở trong trình duyệt tại `http://127.0.0.1:5050`.
Giữ cửa sổ đen mở trong lúc dùng; đóng nó là tắt tool. Lịch tự đăng vẫn chạy kể cả khi tool đang tắt.

## Các tab

- **Soạn bài**
  - **Ghép caption mới**: ghép kho câu theo công thức. Chọn góc bài hoặc để ngẫu nhiên.
  - **Lấy bài viết sẵn**: lấy lần lượt từ 61 bài trong `02_Caption_tuyen_creator.md`.
  - Sửa trực tiếp trong khung soạn. Tool đếm ký tự và báo lỗi: quá 500 ký tự, có emoji, có số tiền cụ thể, còn chỗ `[...]`.
  - Mỗi lần ghép hoặc lấy bài, tool tự gắn **1–2 ảnh ngẫu nhiên** từ kho. Bấm vào ảnh để chọn hoặc bỏ, **+ Thêm ảnh** để nạp ảnh mới từ máy, **Random 1–2 ảnh** để đổi bộ ảnh khác.
  - **Nền tảng đăng**: tick Threads, Facebook, YouTube, TikTok. Bài có thể đăng nhiều kênh cùng lúc.
  - **Video cho YouTube/TikTok**: chọn video trong kho hoặc bấm **Thêm video**. YouTube và TikTok bắt buộc có video; Facebook và Threads không cần.
  - Có 1 ảnh thì Threads/Facebook đăng dạng ảnh đơn, từ 2 ảnh trở lên thì đăng album (Threads tối đa 10 ảnh).
  - Bấm **Lưu nháp**, **Duyệt vào hàng chờ** hoặc **Đăng ngay**.
- **Hàng chờ**: phía trên là ô chỉnh giới hạn đăng. Bên dưới là bài đã duyệt, xếp theo thứ tự đăng, mỗi bài có nút **Sửa** (sửa chữ, ảnh, kênh và video), **Bỏ duyệt**, **Đăng ngay**, **Xoá**. Bài nháp và bài đăng lỗi nằm ở phần cuối.
- **Kho ảnh**: chọn hoặc kéo thả nhiều ảnh cùng lúc. Ảnh lưu trong thư mục dữ liệu `kho_anh`, chép thẳng ảnh vào đó cũng được. Khi đăng, tool tự đổi ảnh sang JPEG và tải lên ImgBB/Litterbox để nền tảng lấy về. Ảnh gốc vẫn nằm trên máy.
- **Kho video**: chọn hoặc kéo thả video (mp4, mov, webm, m4v), tối đa 4GB mỗi file. Video lưu trong `kho_video`. YouTube tải thẳng lên; TikTok tải lên dạng nháp vào hộp thư.
- **Kênh**: xem kênh nào đã cấu hình và file cần tạo trong thư mục dữ liệu.
- **Đã đăng**: thời gian, nội dung, kênh, lượt xem, tim, bình luận, đăng lại, và link mở bài. Bấm **Cập nhật số liệu từ Threads** để lấy số mới (chỉ áp dụng cho bài Threads).
- **Phân tích**: tổng quan, các bài nhiều bình luận nhất, bình luận trung bình theo góc bài, lượt xem trung bình theo giờ đăng (số liệu Threads).

## Nhiều tài khoản Threads

- Tab **Tài khoản**: thêm tài khoản bằng cách dán token (token lấy trong app Meta, mục User Token Generator, tài khoản phải đã chấp nhận lời mời tester). Mỗi tài khoản có giới hạn, công tắc Tự động đăng, nút bật/tắt, đổi token riêng.
- Ô chọn ở góc trên: **Tất cả tài khoản** hoặc chọn một tài khoản. Bài mới được gắn vào tài khoản đang chọn; khi chọn "Tất cả", bài đi vào tài khoản đầu tiên đang bật.
- Lịch đăng xử lý lần lượt từng tài khoản đang bật, cách nhau 45 giây. Mỗi tài khoản đăng tối đa 1 bài mỗi lượt và tuân theo giới hạn riêng.
- Tài khoản đã có bài đăng qua tool không xoá được, chỉ tắt được, để giữ lịch sử.

## Lịch tự đăng

- Task Scheduler, tên lịch **Threads - Dang bai tuyen creator**, kiểm tra **mỗi 12 phút**.
- Mỗi tài khoản chỉ được đăng **trong giờ vàng** của nó (mặc định 11:00–14:00 và 19:30–01:00) và khi **không tạm nghỉ**. Nút "Đăng ngay" thì đăng được bất cứ lúc nào.
- Mỗi lượt đăng 1 bài lên **tất cả kênh đã chọn** của bài đó, nếu chưa chạm giới hạn:
  1. Còn bài đã duyệt thì đăng bài duyệt sớm nhất.
  2. Hàng chờ trống mà đang bật **Tự động đăng** thì tool tự tạo bài và đăng luôn. Có 7 công thức (Khoe ngắn, Tổng kết tuần, Quan điểm tranh cãi, Sai lầm cho đến khi, Hỏi ý kiến, Chuỗi hướng dẫn, Bài tuyển dài). Công thức được chọn theo trọng số **học từ số liệu thật** của tài khoản đó (14 ngày gần nhất). Mỗi bài kèm 1–2 ảnh ngẫu nhiên, bài khoe kết quả tự làm mờ ảnh, không trùng nội dung bài cũ.
  3. Tắt Tự động đăng thì lịch chỉ đăng bài đã duyệt.
- Mỗi bài tự gắn **1 thẻ chủ đề** (mặc định "CapCut") và tự đăng **bình luận đầu** (link nhóm Zalo) nếu tài khoản có cài. Chuỗi bài được đăng thành các trả lời nối tiếp, bình luận link nằm ở cuối chuỗi. Bình luận và chuỗi cần quyền `threads_manage_replies` cùng token mới; thiếu quyền thì bài chính vẫn lên, log ghi cảnh báo.
- Cứ khoảng 3 giờ, lịch tự cập nhật số liệu các bài 3 ngày gần nhất.
- Cài giờ vàng, thẻ chủ đề, bình luận đầu, ngày tạm nghỉ, tự làm mờ ảnh ở tab **Tài khoản**, rồi bấm **Lưu cài đặt**.
- Bài tự tạo chỉ đăng Threads (không có video). Muốn đăng Facebook/YouTube/TikTok thì soạn hoặc sửa bài và tick kênh tương ứng.
- **Đăng ảnh:** Threads chỉ nhận ảnh qua link trên mạng, nên lúc đăng tool đưa một bản tạm của ảnh lên chỗ trung gian (ảnh gốc vẫn nằm trên máy):
  - Có key trong `imgbb_key.txt` thì dùng **ImgBB**, bản tạm tự xoá sau 1 ngày. Nên dùng cách này.
  - Chưa có key thì thử Litterbox, nhưng dịch vụ này hay chặn.
  - Không tải được ảnh thì bài vẫn được đăng dạng chữ, và log ghi lại ảnh bị bỏ. Facebook cũng dùng cách này để lấy ảnh.
- Kết quả ghi vào `run_log.txt` trong thư mục dữ liệu. Khi hàng chờ còn dưới 5 bài, log có dòng cảnh báo.
- Giới hạn áp dụng cho cả đăng tay lẫn tự đăng, **chỉnh được ở tab Tài khoản**. Hiện đặt 1 bài/giờ, 6 bài/ngày, cách nhau 75 phút, vì số liệu cho thấy đăng dày làm giảm lượt xem của từng bài (xem `04_Kien_thuc_Threads_viral.md`). Threads API cho tối đa 250 bài/ngày.
- **Soạn chuỗi bài:** trong khung soạn, ngăn các phần bằng một dòng `---`. **Làm mờ ảnh:** tick ô "Làm mờ ảnh" dưới phần chọn ảnh.
- **Quy tắc viết tool tự kiểm tra:** không viết tắt (cmt, lun, ko...), không câu kiểu "bình luận MẪU", không emoji, không con số thu nhập khi bài không có ảnh làm bằng chứng.

## Cần chuẩn bị

1. **Token Threads**: dán vào `token.txt` (dòng dưới dòng `#`).
2. **Muốn có số liệu Threads** (lượt xem, tim, bình luận): vào Meta → Use cases → Customize → Permissions and features, bấm **Add** ở `threads_manage_insights`. Sau đó vào Settings → **Generate Access Token** để tạo token mới, rồi dán thay vào `token.txt`.
3. **Facebook Page**: tạo Meta app, lấy Page ID và Page access token dài hạn, lưu vào `fb_page_id.txt` và `fb_token.txt`. Quyền cần: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`. Có thể đặt biến môi trường `FB_PAGE_ID`, `FB_TOKEN` thay cho file.
4. **YouTube**: bật YouTube Data API v3, tạo OAuth client loại Desktop, tải JSON về thành `youtube_client_secret.json`, rồi chạy `python yt_auth.py`. Tool chỉ đăng video; title lấy từ dòng đầu caption. Mặc định đăng công khai, đổi bằng biến môi trường `YOUTUBE_PRIVACY` (`public`, `unlisted`, `private`).
5. **TikTok**: tạo app tại developers.tiktok.com, bật Content Posting API với scope `video.upload`, lưu `tiktok_client_key.txt` và `tiktok_client_secret.txt`, rồi chạy `python tiktok_auth.py` (thêm `--manual` nếu redirect URI không phải localhost). Tool đưa video vào hộp thư TikTok dưới dạng nháp; bạn mở app TikTok để đăng. Đăng công khai trực tiếp cần TikTok audit và không phù hợp cho tool nội bộ.

Với bản npm/Maven, dùng `threads-studio --auth youtube` hoặc `--auth tiktok` (Maven: `java -jar threads-studio.jar --auth ...`) để chạy bước cấp quyền.

## File dữ liệu

- `data.db`: toàn bộ bài (nháp, đã duyệt, đã đăng), kênh đăng và số liệu. Muốn giữ dữ liệu thì sao lưu file này.
- `generator.py`: kho câu để ghép caption. Muốn thêm hook, quyền lợi hay CTA mới thì thêm vào các danh sách trong file, nhớ không dùng emoji.
- `token.txt`, `imgbb_key.txt`: Threads và nơi lưu ảnh tạm.
- `fb_page_id.txt`, `fb_token.txt`: Facebook Page.
- `youtube_client_secret.json`, `youtube_token.json`: YouTube.
- `tiktok_client_key.txt`, `tiktok_client_secret.txt`, `tiktok_token.json`: TikTok.
- `kho_anh/`, `kho_video/`: kho ảnh và video.
- `run_log.txt`: log lịch tự đăng.

Không đưa các file token/secret lên git hoặc vào image Docker.
