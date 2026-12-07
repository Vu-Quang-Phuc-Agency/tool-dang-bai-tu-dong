"""Sinh caption bằng cách ghép kho câu theo công thức. Xem 00_CONG_THUC_CAPTION.md và 04_Kien_thuc_Threads_viral.md.

Quy tắc chung (rút từ mẹo viral và số liệu thật của 3 tài khoản):
- Dòng đầu là hook mạnh, không mở bài kiểu "Hôm nay tôi sẽ chia sẻ...".
- Không viết tắt (bình luận chứ không phải cmt, luôn chứ không phải lun).
- Không kêu gọi lộ liễu kiểu "bình luận MẪU": kết bằng một câu hỏi tự nhiên để người đọc muốn trả lời.
- Không emoji, chỉ dùng mặt cười gõ bằng chữ và dùng vừa phải.
- Link nhóm không nằm trong bài: tool tự đăng ở bình luận đầu tiên.

generate() trả về (tên góc/công thức, caption, các phần chuỗi bài). Chỉ "Chuỗi hướng dẫn" có phần chuỗi.
Muốn thêm câu mới thì thêm vào các danh sách bên dưới, giữ đúng giọng văn."""
import random

from core import MAX_CHARS, QUESTION_CTAS, problems

# ---------------------------------------------------------------- A. bài tuyển dài
# Mỗi góc bài có hook (dòng đầu, gắt) và câu nỗi đau đi kèm cho khớp ý.
ANGLES = {
    "Đốt tiền khoá học": {
        "hooks": ["Mấy ông bà ơi đừng đốt tiền mua khoá học edit nữa nha",
                  "Bỏ tiền học khoá edit xong rồi sao nữa mấy bà?",
                  "Ai còn tính mua khoá học edit thì đọc bài này trước nha"],
        "pains": ["Học xong biết keyframe, biết chỉnh màu, mà hỏi kiếm tiền từ đâu thì vẫn ngồi gãi đầu =))",
                  "Nhiều bạn bỏ cả triệu mua khoá, học xong vẫn ngồi mò CapCut tới khuya mà chưa kiếm được đồng nào."],
    },
    "Nghiện edit chưa ra tiền": {
        "hooks": ["Ai nghiện edit CapCut mà chưa kiếm được đồng nào giơ tay =))",
                  "Ngồi edit cả buổi tối, đăng lên được vài chục lượt xem, quen không mấy bà?"],
        "pains": ["Edit cho vui thì phí lắm, cái kỹ năng mình đang có là kiếm được tiền luôn đó.",
                  "Kỹ năng thì có, chỉ là chưa ai chỉ chỗ để nó ra tiền thôi."],
    },
    "Sợ lừa đảo": {
        "hooks": ["Nghe tuyển cộng tác viên online là thấy mùi lừa đúng không? Tui hiểu mà",
                  "Từng bị lừa mua khoá kiếm tiền online thì đọc bài này nha"],
        "pains": ["Nên nói thẳng luôn: team tui không thu phí, không bắt cọc, không bắt seeding hay kéo người.",
                  "Bị một lần là sợ cả đời, nên tụi tui nói rõ từ đầu cho mấy bà yên tâm."],
    },
    "Sinh viên": {
        "hooks": ["Sinh viên ơi, tiền trọ tiền ăn mà xin thêm thì ngại đúng không =))",
                  "Sinh viên đi làm thêm đứng cả buổi về rã rời mà cuối tháng vẫn hụt tiền"],
        "pains": ["Trong khi tối nào cũng ngồi edit CapCut cho vui.",
                  "Có cách làm ngay ở phòng trọ, giờ nào rảnh thì làm, không ảnh hưởng lịch học."],
    },
    "Mẹ bỉm": {
        "hooks": ["Các mẹ bỉm ở nhà trông con mà muốn có thêm đồng ra đồng vào thì đọc bài này nha",
                  "Con ngủ trưa được một tiếng, mẹ ngồi lướt điện thoại rồi lại tiếc thời gian =))"],
        "pains": ["Không cần ra ngoài, không cần vốn, con ngủ thì mẹ ngồi làm.",
                  "Có cách để khoảng thời gian rảnh đó ra thêm chút thu nhập ngay tại nhà."],
    },
    "Mất việc, tìm việc": {
        "hooks": ["Mất việc rồi, đi phỏng vấn mãi chưa có chỗ, ngồi nhà lướt tin tuyển dụng tới mỏi mắt",
                  "Đang thất nghiệp mà sợ mấy bài tuyển dụng toàn lùa gà đúng không mấy bà?"],
        "pains": ["Trong lúc chờ, thử làm một thứ có thể ra thu nhập ngay tại nhà xem sao.",
                  "Tui hiểu cảm giác đó, nên bài này nói thật, không vẽ vời."],
    },
    "Dân văn phòng": {
        "hooks": ["Ngồi văn phòng cả ngày, tháng nào cũng chờ lương như chờ crush nhắn tin =))",
                  "Dân văn phòng tối về chỉ lướt điện thoại tới khuya thì đọc bài này nha"],
        "pains": ["Thử làm thêm một thứ nhẹ nhàng buổi tối xem, không ảnh hưởng việc chính.",
                  "Cùng khoảng thời gian lướt đó có thể thành giờ làm thêm."],
    },
    "Lướt TikTok cả ngày": {
        "hooks": ["Một ngày mấy bà lướt TikTok bao lâu? Có hôm lướt cả buổi tối mà không nhớ đã xem gì =))",
                  "Lướt hết TikTok lại sang Threads, ngày nào cũng vậy đúng không mấy bà?"],
        "pains": ["Cùng khoảng thời gian đó, có người ngồi làm mẫu CapCut và có thu nhập.",
                  "Đổi giờ lướt thành giờ ra tiền thử xem."],
    },
    "Edit thuê bị ép giá": {
        "hooks": ["Nhận edit thuê mà bị ép giá, sửa chục lần, cuối cùng khách còn bùng =))",
                  "Dân edit thuê mệt mỏi vì khách hối deadline thì đọc bài này nha"],
        "pains": ["Làm mẫu CapCut thì khác: không có khách hối, không ai ép giá.",
                  "Có cách dùng tay nghề edit mà không phải chiều khách."],
    },
    "Mẫu bị loại hoài": {
        "hooks": ["Ai làm mẫu CapCut bị loại hoài giơ tay =))",
                  "Tự mò làm mẫu CapCut mà gửi mẫu nào bị loại mẫu đó hả mấy bà?"],
        "pains": ["Tự mò thì dễ sai lắm: sai tỉ lệ, nhạc không hợp lệ, hiệu ứng quá tay mà không ai chỉ sai chỗ nào.",
                  "Cái thiếu là một người xem mẫu và chỉ đúng chỗ cần sửa."],
    },
    "Không cần lên hình": {
        "hooks": ["Không cần mặt đẹp, không cần lên hình vẫn kiếm được từ CapCut nha mấy bà",
                  "Hướng nội, ngại show mặt mà vẫn muốn có thu nhập online thì đọc bài này"],
        "pains": ["Vì làm mẫu là làm phía sau, người khác dùng mẫu của bạn để đăng video.",
                  "Không cần kênh to, không cần nhiều người theo dõi, chỉ cần làm mẫu tốt."],
    },
    "Mẫu video AI": {
        "hooks": ["Không biết keyframe, không biết masking vẫn làm mẫu CapCut được nha mấy bà",
                  "Giờ làm mẫu CapCut không cần edit giỏi nữa đâu mấy bà ơi"],
        "pains": ["CapCut có chương trình mẫu video AI, phần khó nhất chỉ là biết làm sao cho mẫu được duyệt.",
                  "Nhiều người tự mò mẫu AI vẫn bị loại vì không biết chuẩn duyệt."],
    },
    "Đi ngược": {
        "hooks": ["Lười mà muốn có tiền thì đừng vào team tui nha =))",
                  "Nói trước: làm mẫu CapCut không hợp với tất cả mọi người"],
        "pains": ["Không hợp nếu bạn muốn tiền về ngay ngày đầu hay bỏ cuộc khi mẫu bị loại. Hợp nếu bạn chịu học, chịu sửa.",
                  "Vẫn phải học, phải làm, phải sửa. Nhưng chịu làm thì tụi tui lo phần còn lại."],
    },
    "Cuối năm cần tiền Tết": {
        "hooks": ["Sắp Tết rồi mà ví vẫn mỏng như lá lúa hả mấy bà",
                  "Tết này về quê bị hỏi lương tháng bao nhiêu thì trả lời sao mấy bà =))"],
        "pains": ["Còn kịp chuẩn bị đó, có cách làm thêm ngay tại nhà.",
                  "Biến thời gian lướt điện thoại mỗi tối thành tiền tiêu Tết đi."],
    },
}

CURIOSITY = [
    "Có một cách kiếm tiền từ CapCut mà nhiều dân edit vẫn chưa biết.",
    "Ít ai để ý CapCut còn trả tiền cho người làm mẫu.",
    "Chỗ để kỹ năng edit ra tiền nằm ngay trong CapCut luôn.",
]

MONEY = [
    "CapCut đang trả tiền cho người làm mẫu, mẫu bạn làm được người khác bấm dùng là có thu nhập.",
    "Bạn làm template, người khác dùng, CapCut trả tiền cho bạn.",
    "Làm mẫu là làm template cho người khác dùng, mẫu được dùng là CapCut trả tiền cho người làm.",
]

INTROS = ["Team tui đang nhận thêm người:", "Team tui đang tuyển người làm mẫu:",
          "Quyền lợi khi vào team:", "Team tui đang chỉ từ đầu:"]

BENEFITS = [
    "Đào tạo miễn phí từ con số 0", "Có người kèm sửa từng mẫu", "Làm online, giờ giấc tự do",
    "Vừa học vừa có thêm thu nhập", "Góp ý mẫu tới khi được duyệt", "Cập nhật trend mẫu đều đặn",
    "Làm trên điện thoại cũng được", "Học chậm cũng có người kèm",
]

ANTI_DOUBT = ["Không phí, không cọc, không bán khoá", "Không thu bất kỳ khoản phí nào",
              "Không cọc, không seeding, không kéo người"]

# Kết bài bằng câu hỏi tự nhiên (không xin bình luận lộ liễu)
CTAS = QUESTION_CTAS


# ---------------------------------------------------------------- B. các công thức ngắn
# openers -> results -> jokes (không bắt buộc) -> ctas. Mỗi công thức là một cách mở bài khác nhau.
SHORT_STYLES = {
    # Học từ @minhminh_0196, đang chạy tốt nhất theo số liệu. Nên đi kèm ảnh Trung tâm phần thưởng thật.
    "Khoe ngắn": {
        "openers": ["Luỵ CapCut thật rồi chứ không đùa =))", "Mỗi ngày mở app ra là thấy tiền nhảy, ghiền ghê =))",
                    "Ai bảo làm mẫu CapCut hết thời đâu :))", "Sáng ngủ dậy việc đầu tiên là mở CapCut xem mẫu chạy tới đâu =))",
                    "Tuần này mẫu chạy ngon quá mấy bà ơi :))", "Nhìn trung tâm phần thưởng mà cười một mình nãy giờ =))",
                    "Làm mẫu CapCut đúng là không có điểm dừng :))", "Hôm nay lại là một ngày luỵ CapCut =))",
                    "Mấy bà ơi tui nghiện làm mẫu thật rồi :))", "Mở mắt ra là xem mẫu chạy tới đâu, quen tay luôn rồi =))",
                    "Ai còn nghĩ làm mẫu CapCut là chuyện xa vời thì nhìn đây nè :))", "Đúng là ở nhà làm mẫu cũng vui ghê =))"],
        "results": ["Mẫu làm từ tuần trước giờ vẫn có người dùng đều đều", "Tối rảnh làm vài mẫu mà ngày nào cũng có tiền về thêm",
                    "Tiền cứ cập nhật mỗi ngày, nhìn mà có động lực ghê", "Mẫu nào cũng có người bấm dùng, sướng gì đâu",
                    "Không lên hình, không bán hàng, chỉ ngồi làm mẫu thôi đó", "Mẫu AI làm có mười mấy phút mà vẫn có người dùng",
                    "Mẫu cũ đăng lâu rồi giờ vẫn còn người bấm dùng", "Làm trên điện thoại thôi chứ không cần máy xịn gì đâu"],
        "jokes": ["Cứ đà này chắc tui đóng khung app CapCut treo đầu giường :))", "Có khi nghỉ đi làm, ở nhà làm mẫu toàn thời gian luôn quá =))",
                  "Mẹ tui hỏi suốt ngày ôm điện thoại làm gì, giờ thì hết hỏi rồi =))", "Chắc phải đổi tên thành Thánh làm mẫu luôn quá :))",
                  "Người ta luỵ tình, tui luỵ CapCut =))", "Đi ngủ cũng mơ thấy keyframe luôn rồi mấy bà ơi :))",
                  "Bạn bè rủ đi chơi mà tui chỉ muốn ở nhà làm mẫu =))", "Chắc phải in hình logo CapCut lên áo mặc đi chơi quá :))"],
        "ctas": ["", "", "Mấy bà đã từng thử làm mẫu chưa?", "Có ai cũng đang luỵ CapCut giống tui không?",
                 "Ai muốn biết tui bắt đầu từ đâu thì hỏi nha, tui chỉ miễn phí", "Mấy bà đoán xem tui làm mẫu được bao lâu rồi?"],
    },
    # Chuyên mục định kỳ "Đến hẹn lại lên": bài có lượt xem cao nhất từ trước tới giờ.
    "Tổng kết tuần": {
        "openers": ["Đến hẹn lại lên nha mấy bà =))", "Tổng kết tuần như đã hứa nè mấy bà :))", "Lại là bài tổng kết tuần đây mấy ní =))"],
        "results": ["Tuần này tui đăng thêm mấy mẫu lên CapCut, mẫu nào cũng có người dùng", "Tuần rồi làm mẫu buổi tối thôi mà kết quả ngon vãi",
                    "Tuần này mẫu AI chạy tốt hơn hẳn tuần trước luôn", "Đăng mẫu đều tay cả tuần, nhìn kết quả mà mát lòng"],
        "jokes": ["Tuần sau quyết đăng nhiều hơn nữa, ai cản tui hông :))", "Cứ đà này cuối năm khỏi lo tiền Tết luôn =))",
                  "Ghiền làm mẫu tới mức cuối tuần cũng không muốn đi chơi =))"],
        "ctas": ["Tuần này mấy bà làm được gì rồi, kể tui nghe với?", "Mấy bà có muốn tui làm tổng kết kỹ hơn vào tuần sau không?",
                 "Nhiều bà hỏi cách làm quá nên tui gom vào nhóm rồi, link ở bình luận đầu nha"],
    },
    # Mẹo: hook thú nhận sai lầm + cú ngoặt "cho đến khi..."
    "Sai lầm, cho đến khi": {
        "openers": ["Tui đã sai khi nghĩ CapCut chỉ để edit video cho vui, cho đến khi...",
                    "Tui từng nghĩ làm mẫu CapCut là lùa gà, cho đến khi tự tay làm thử.",
                    "Tui đã sai lầm khi bỏ tiền mua khoá edit, cho đến khi biết chuyện này.",
                    "Tui từng nghĩ phải edit thật giỏi mới kiếm được tiền, cho đến khi làm mẫu đầu tiên.",
                    "Tui đã nghĩ làm mẫu là việc của dân chuyên, cho đến khi thấy mẫu của mình có người dùng."],
        "results": ["Hoá ra CapCut trả tiền cho người làm mẫu, mẫu nào được dùng nhiều là có thu nhập.",
                    "Mẫu đầu tiên làm vụng lắm mà vẫn có người bấm dùng, lúc đó mới thấy mình nghĩ sai.",
                    "Cái khó không phải là edit giỏi, mà là biết làm mẫu sao cho người khác dễ dùng.",
                    "Giờ tối nào cũng ngồi làm vài mẫu, nhẹ nhàng mà có thêm thu nhập."],
        "jokes": ["Biết sớm hơn thì đỡ tốn bao nhiêu tiền khoá học =))", "Giờ nhìn lại thấy mình hồi đó buồn cười ghê :))", ""],
        "ctas": ["Mấy bà có từng nghĩ sai như tui không?", "Mấy bà từng sai lầm gì khi mới học edit?",
                 "Ai đang nghĩ giống tui hồi đó thì kể tui nghe với."],
    },
    # Quan điểm mạnh, tranh cãi: bài "Đừng vào team tui nếu bạn..." nhiều bình luận nhất từ trước tới giờ.
    "Quan điểm tranh cãi": {
        "openers": ["Nói thật: phần lớn khoá học edit bây giờ là phí tiền.",
                    "Quan điểm cá nhân: làm mẫu CapCut dễ có thu nhập hơn nhận edit thuê.",
                    "Ai nói làm mẫu CapCut là lùa gà thì chắc chưa thử thật bao giờ.",
                    "Edit đẹp chưa chắc kiếm được tiền, biết làm mẫu mới kiếm được.",
                    "Đừng vào team tui nếu bạn chỉ muốn ngồi không mà có tiền.",
                    "Học edit 3 tháng không bằng làm 10 mẫu thật, tui nói thẳng vậy luôn."],
        "results": ["Kỹ năng thì tự học được, cái khó là biết làm ra thứ người khác chịu dùng.",
                    "Người ta dùng mẫu vì nó tiện, không phải vì nó cầu kỳ.",
                    "Làm mẫu là việc thật, phải học, phải sửa, phải bắt trend. Chịu làm thì có kết quả.",
                    "Khoá học dạy kỹ thuật, còn làm mẫu dạy mình làm ra thứ có người dùng."],
        "jokes": [""],
        "ctas": ["Mấy bà đồng ý hay phản đối?", "Theo mấy bà thì sao? Tui sai chỗ nào cứ nói thẳng nha.",
                 "Ai nghĩ khác thì vào tranh luận với tui nha.", "Mấy bà đứng về phía nào?"],
    },
    # Hỏi đáp, bình chọn: kéo bình luận bằng câu hỏi thật.
    "Hỏi ý kiến": {
        "openers": ["Hỏi thật: mấy bà biết CapCut trả tiền cho người làm mẫu chưa?",
                    "Nếu mỗi tối có thêm chút thu nhập từ việc làm mẫu CapCut, mấy bà sẽ dùng tiền đó làm gì?",
                    "Mấy bà dùng CapCut để làm gì nhiều nhất?",
                    "Điều gì đang cản mấy bà thử kiếm tiền online?",
                    "Mấy bà thích làm mẫu kiểu nào nhất?"],
        "results": ["Tui hỏi vì thấy nhiều người dùng CapCut mỗi ngày mà chưa từng nghe tới chuyện này.",
                    "1. Edit video đi chơi\n2. Làm clip đăng TikTok\n3. Làm mẫu để có thêm thu nhập",
                    "1. Sợ bị lừa\n2. Không biết bắt đầu từ đâu\n3. Nghĩ mình không đủ giỏi",
                    "1. Mẫu nhạc theo trend\n2. Mẫu ảnh kỷ niệm\n3. Mẫu video AI",
                    "Tui tò mò thật đó, mấy bà trả lời thật lòng nha."],
        "jokes": [""],
        "ctas": ["Trả lời bằng số hoặc kể chi tiết luôn cũng được.", "Mấy bà chọn số mấy?",
                 "Tui đọc hết bình luận và trả lời từng người nha."],
    },
}

# ---------------------------------------------------------------- C. chuỗi hướng dẫn (bài chính + các phần trả lời nối nhau)
THREAD_OPENERS = [
    "Lưu lại nếu mấy bà muốn làm mẫu CapCut mà chưa biết bắt đầu từ đâu. Tui tóm gọn trong mấy bước dưới đây.",
    "Làm mẫu CapCut từ con số 0, tui chia thành từng bước cho dễ làm theo nha.",
    "Nhiều bà hỏi làm mẫu CapCut bắt đầu thế nào, tui viết hẳn một chuỗi hướng dẫn luôn.",
]
THREAD_STEPS = [
    ["Bước 1: Mở CapCut, tìm phần dành cho nhà sáng tạo mẫu và đăng ký theo hướng dẫn trong ứng dụng.",
     "Bước 1: Đăng ký làm nhà sáng tạo mẫu ngay trong CapCut, làm theo từng bước ứng dụng hướng dẫn là được."],
    ["Bước 2: Chọn trend đang lên. Mẫu bắt trend sớm thường được dùng nhiều hơn mẫu đẹp mà trễ trend.",
     "Bước 2: Lướt xem trend nào đang lên rồi làm theo. Bắt trend sớm quan trọng hơn làm thật cầu kỳ."],
    ["Bước 3: Làm mẫu gọn, chỗ thay ảnh hoặc video phải rõ ràng. Mẫu càng dễ dùng thì càng nhiều người dùng.",
     "Bước 3: Giữ mẫu đơn giản, dễ thay nội dung. Người ta dùng mẫu vì nó tiện."],
    ["Bước 4: Viết mô tả rõ ràng, chọn từ khoá đúng rồi gửi duyệt. Bị loại thì xem lý do, sửa và gửi lại.",
     "Bước 4: Gửi duyệt kèm mô tả rõ ràng. Mẫu bị loại thì đọc lý do, sửa lại là được, ai cũng từng bị loại."],
]
THREAD_ENDINGS = [
    "Team tui có người kèm từng bước, không thu phí. Mấy bà đang kẹt ở bước nào?",
    "Làm tới bước nào thấy khó thì hỏi tui nha. Mấy bà muốn tui viết kỹ bước nào hơn?",
]

# Trọng số ban đầu khi một công thức chưa đủ số liệu (core.style_weights sẽ tự học lại từ số liệu thật)
STYLE_PRIOR = {"Khoe ngắn": 1.0, "Tổng kết tuần": 1.0, "Quan điểm tranh cãi": 1.0, "Sai lầm, cho đến khi": 0.9,
               "Hỏi ý kiến": 0.8, "Chuỗi hướng dẫn": 0.6, "Bài tuyển dài": 0.5}

STYLES = ["Bài tuyển dài"] + list(SHORT_STYLES) + ["Chuỗi hướng dẫn"]


def generate_short(style, tries=40):
    s = SHORT_STYLES[style]
    for _ in range(tries):
        lines = [random.choice(s["openers"]), random.choice(s["results"])]
        joke = random.choice(s["jokes"])
        if joke and (style == "Tổng kết tuần" or random.random() < 0.8):
            lines.append(joke)
        cta = random.choice(s["ctas"])
        if cta:
            lines.append(cta)
        text = "\n".join(lines)
        if not problems(text) and 60 <= len(text) <= 320:
            return style, text, []
    return None


def generate_thread():
    main = random.choice(THREAD_OPENERS)
    parts = [random.choice(opts) for opts in THREAD_STEPS] + [random.choice(THREAD_ENDINGS)]
    if problems(main) or any(problems(p) for p in parts):
        return None
    return "Chuỗi hướng dẫn", main, parts


def generate(angle=None, tries=40, style=None):
    """Trả về (góc/công thức, caption, các phần chuỗi bài) đạt luật.
    Bài tuyển dài 380-495 ký tự; các công thức ngắn 60-320 ký tự."""
    if style in SHORT_STYLES:
        return generate_short(style)
    if style == "Chuỗi hướng dẫn":
        return generate_thread()
    best = None
    for _ in range(tries):
        name = angle if angle in ANGLES else random.choice(list(ANGLES))
        a = ANGLES[name]
        parts = [random.choice(a["hooks"]), random.choice(a["pains"])]
        if random.random() < 0.5:
            parts.append(random.choice(CURIOSITY))
        parts.append(random.choice(MONEY))
        bens = random.sample(BENEFITS, 2) + [random.choice(ANTI_DOUBT)]
        parts.append(random.choice(INTROS) + "\n" + "\n".join("- " + b for b in bens))
        parts.append(random.choice(CTAS))
        text = "\n".join(parts)
        if problems(text):
            continue
        if 380 <= len(text) <= 495:
            return name, text, []
        if len(text) <= MAX_CHARS - 5 and (best is None or len(text) > len(best[1])):
            best = (name, text, [])
    return best
