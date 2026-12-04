# Threads Studio

Web app chạy trên máy để soạn, duyệt, đăng và theo dõi bài Threads tuyển creator CapCut.

## Mở tool

Bấm đúp **`Mo_Tool.bat`** ở thư mục `D:\Threads Tuyển Creator CapCut`. Tool tự mở trong trình duyệt tại `http://127.0.0.1:5050`.
Giữ cửa sổ đen mở trong lúc dùng; đóng nó là tắt tool. Lịch tự đăng vẫn chạy kể cả khi tool đang tắt.

## Các tab

- **Soạn bài**
  - **Ghép caption mới**: ghép kho câu theo công thức. Chọn góc bài hoặc để ngẫu nhiên.
  - **Lấy bài viết sẵn**: lấy lần lượt từ 61 bài trong `02_Caption_tuyen_creator.md`.
  - Sửa trực tiếp trong khung soạn. Tool đếm ký tự và báo lỗi: quá 500 ký tự, có emoji, có số tiền cụ thể, còn chỗ `[...]`.
  - Mỗi lần ghép hoặc lấy bài, tool tự gắn **1–2 ảnh ngẫu nhiên** từ kho. Bấm vào ảnh để chọn hoặc bỏ, **+ Thêm ảnh** để nạp ảnh mới từ máy, **Random 1–2 ảnh** để đổi bộ ảnh khác.
  - Có 1 ảnh thì đăng dạng ảnh đơn, từ 2 ảnh trở lên thì đăng dạng album (tối đa 10 ảnh).
  - Bấm **Lưu nháp**, **Duyệt vào hàng chờ** hoặc **Đăng ngay**.
- **Hàng chờ**: phía trên là ô chỉnh giới hạn đăng. Bên dưới là bài đã duyệt, xếp theo thứ tự đăng, mỗi bài có nút **Sửa** (sửa cả chữ lẫn ảnh), **Bỏ duyệt**, **Đăng ngay**, **Xoá**. Bài nháp và bài đăng lỗi nằm ở phần cuối.
- **Kho ảnh**: chọn hoặc kéo thả nhiều ảnh cùng lúc. Ảnh lưu trong `tool\kho_anh`, chép thẳng ảnh vào thư mục đó cũng được. Khi đăng, tool tự đổi ảnh sang JPEG, tải lên **Litterbox** để Threads lấy về. Link Litterbox tự xoá sau 24 giờ, ảnh gốc vẫn nằm trên máy.
- **Đã đăng**: thời gian, nội dung, lượt xem, tim, bình luận, đăng lại, và link mở bài. Bấm **Cập nhật số liệu từ Threads** để lấy số mới.
- **Phân tích**: tổng quan, các bài nhiều bình luận nhất, bình luận trung bình theo góc bài, lượt xem trung bình theo giờ đăng.

## Nhiều tài khoản Threads

- Tab **Tài khoản**: thêm tài khoản bằng cách dán token (token lấy trong app Meta, mục User Token Generator, tài khoản phải đã chấp nhận lời mời tester). Mỗi tài khoản có giới hạn, công tắc Tự động đăng, nút bật/tắt, đổi token riêng.
- Ô chọn ở góc trên: **Tất cả tài khoản** hoặc chọn một tài khoản. Bài mới được gắn vào tài khoản đang chọn; khi chọn "Tất cả", bài đi vào tài khoản đầu tiên đang bật.
- Lịch đăng xử lý lần lượt từng tài khoản đang bật, cách nhau 45 giây. Mỗi tài khoản đăng tối đa 1 bài mỗi lượt và tuân theo giới hạn riêng.
- Tài khoản đã có bài đăng qua tool không xoá được, chỉ tắt được, để giữ lịch sử.

## Lịch tự đăng

- Task Scheduler, tên lịch **Threads - Dang bai tuyen creator**, chạy **mỗi 12 phút, suốt 24 giờ**.
- Mỗi lượt đăng 1 bài, nếu chưa chạm giới hạn:
  1. Còn bài đã duyệt thì đăng bài duyệt sớm nhất.
  2. Hàng chờ trống mà đang bật **Tự động đăng** (công tắc ở tab Hàng chờ, mặc định bật) thì tool tự tạo bài và đăng luôn, không cần duyệt. Cứ 3 bài thì có 1 bài tuyển dài (ưu tiên lấy từ kho bài viết sẵn) và 2 bài khoe ngắn, thỉnh thoảng có bài tổng kết tuần. Mỗi bài kèm 1–2 ảnh ngẫu nhiên, không trùng nội dung bài cũ.
  3. Tắt Tự động đăng thì lịch chỉ đăng bài đã duyệt.
- **Đăng ảnh:** Threads chỉ nhận ảnh qua link trên mạng, nên lúc đăng tool đưa một bản tạm của ảnh lên chỗ trung gian (ảnh gốc vẫn nằm trên máy):
  - Có key trong `imgbb_key.txt` thì dùng **ImgBB**, bản tạm tự xoá sau 1 ngày. Nên dùng cách này.
  - Chưa có key thì thử Litterbox, nhưng dịch vụ này hay chặn.
  - Không tải được ảnh thì bài vẫn được đăng dạng chữ, và log ghi lại ảnh bị bỏ.
- Kết quả ghi vào `tool\run_log.txt`. Khi hàng chờ còn dưới 5 bài, log có dòng cảnh báo.
- Giới hạn mặc định, áp dụng cho cả đăng tay lẫn tự đăng, **chỉnh được ở tab Hàng chờ**: 5 bài/giờ, 120 bài/ngày, 2 bài cách nhau ít nhất 10 phút. Threads API cho tối đa 250 bài/ngày.
- Đăng 5 bài/giờ thì mỗi giờ cần 5 bài đã duyệt. Hàng chờ hết bài thì lịch dừng, chờ bạn duyệt thêm.

## Cần chuẩn bị

1. **Token Threads**: dán vào `tool\token.txt` (dòng dưới dòng `#`).
2. **Muốn có số liệu** (lượt xem, tim, bình luận): vào Meta → Use cases → Customize → Permissions and features, bấm **Add** ở `threads_manage_insights`. Sau đó vào Settings → **Generate Access Token** để tạo token mới, rồi dán thay vào `token.txt`.

## File dữ liệu

- `data.db`: toàn bộ bài (nháp, đã duyệt, đã đăng) và số liệu. Muốn giữ dữ liệu thì sao lưu file này.
- `generator.py`: kho câu để ghép caption. Muốn thêm hook, quyền lợi hay CTA mới thì thêm vào các danh sách trong file, nhớ không dùng emoji.
