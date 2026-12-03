"""Sinh caption bằng cách ghép kho câu theo công thức:
Tiêu cực + Hook -> Nỗi đau/Tò mò -> Tiền -> Quyền lợi -> Chống nghi ngờ -> CTA "MẪU".
Muốn thêm câu mới thì cứ thêm vào các danh sách bên dưới, giữ đúng giọng văn và không dùng emoji."""
import random

from core import MAX_CHARS, problems

# Mỗi góc bài có hook (dòng đầu, gắt) và câu nỗi đau đi kèm cho khớp ý.
ANGLES = {
    "Đốt tiền khoá học": {
        "hooks": ["Mấy ông bà ơi đừng đốt tiền mua khoá học edit nữa nha",
                  "Bỏ tiền học khoá edit xong rồi sao nữa mấy bà?",
                  "Ai còn tính mua khoá học edit thì đọc bài này trước nha"],
        "pains": ["Học xong biết keyframe, biết chỉnh màu, mà hỏi kiếm tiền từ đâu thì vẫn ngồi gãi đầu =)))",
                  "Nhiều bạn bỏ cả triệu mua khoá, học xong vẫn ngồi mò CapCut tới khuya mà chưa kiếm được đồng nào =)))"],
    },
    "Nghiện edit chưa ra tiền": {
        "hooks": ["Ai nghiện edit CapCut mà chưa kiếm được đồng nào giơ tay =)))",
                  "Ngồi edit cả buổi tối, đăng lên được vài chục view, quen không mấy bà?"],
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
        "hooks": ["Sinh viên ơi, tiền trọ tiền ăn mà xin thêm thì ngại đúng không =)))",
                  "Sinh viên đi làm thêm đứng cả buổi về rã rời mà cuối tháng vẫn hụt tiền"],
        "pains": ["Trong khi tối nào cũng ngồi edit CapCut cho vui.",
                  "Có cách làm ngay ở phòng trọ, giờ nào rảnh thì làm, không ảnh hưởng lịch học."],
    },
    "Mẹ bỉm": {
        "hooks": ["Các mẹ bỉm ở nhà trông con mà muốn có thêm đồng ra đồng vào thì đọc bài này nha",
                  "Con ngủ trưa được một tiếng, mẹ ngồi lướt điện thoại rồi lại tiếc thời gian =)))"],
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
        "hooks": ["Ngồi văn phòng cả ngày, tháng nào cũng chờ lương như chờ crush nhắn tin =)))",
                  "Dân văn phòng tối về chỉ lướt điện thoại tới khuya thì đọc bài này nha"],
        "pains": ["Thử làm thêm một thứ nhẹ nhàng buổi tối xem, không ảnh hưởng việc chính.",
                  "Cùng khoảng thời gian lướt đó có thể thành giờ làm thêm."],
    },
    "Lướt TikTok cả ngày": {
        "hooks": ["Một ngày mấy bà lướt TikTok bao lâu? Có hôm lướt cả buổi tối mà không nhớ đã xem gì =)))",
                  "Lướt hết TikTok lại sang Threads, ngày nào cũng vậy đúng không mấy bà?"],
        "pains": ["Cùng khoảng thời gian đó, có người ngồi làm mẫu CapCut và có thu nhập.",
                  "Đổi giờ lướt thành giờ ra tiền thử xem."],
    },
    "Edit thuê bị ép giá": {
        "hooks": ["Nhận edit thuê mà bị ép giá, sửa chục lần, cuối cùng khách còn bùng =)))",
                  "Dân edit thuê mệt mỏi vì khách hối deadline thì đọc bài này nha"],
        "pains": ["Làm mẫu CapCut thì khác: không có khách hối, không ai ép giá.",
                  "Có cách dùng tay nghề edit mà không phải chiều khách."],
    },
    "Mẫu bị loại hoài": {
        "hooks": ["Ai làm mẫu CapCut bị loại hoài giơ tay =)))",
                  "Tự mò làm mẫu CapCut mà gửi mẫu nào bị loại mẫu đó hả mấy bà?"],
        "pains": ["Tự mò thì dễ sai lắm: sai tỉ lệ, nhạc không hợp lệ, hiệu ứng quá tay mà không ai chỉ sai chỗ nào.",
                  "Cái thiếu là một người xem mẫu và chỉ đúng chỗ cần sửa."],
    },
    "Không cần lên hình": {
        "hooks": ["Không cần mặt đẹp, không cần lên hình vẫn kiếm được từ CapCut nha mấy bà",
                  "Hướng nội, ngại show mặt mà vẫn muốn có thu nhập online thì đọc bài này"],
        "pains": ["Vì làm mẫu là làm phía sau, người khác dùng mẫu của bạn để đăng video.",
                  "Không cần kênh to, không cần follow, chỉ cần làm mẫu tốt."],
    },
    "Mẫu video AI": {
        "hooks": ["Không biết keyframe, không biết masking vẫn làm mẫu CapCut được nha mấy bà",
                  "Giờ làm mẫu CapCut không cần edit giỏi nữa đâu mấy bà ơi"],
        "pains": ["CapCut có chương trình mẫu video AI, phần khó nhất chỉ là biết làm sao cho mẫu được duyệt.",
                  "Nhiều người tự mò mẫu AI vẫn bị loại vì không biết chuẩn duyệt."],
    },
    "Đi ngược": {
        "hooks": ["Lười mà muốn có tiền thì đừng vào team tui nha =)))",
                  "Nói trước: làm mẫu CapCut không hợp với tất cả mọi người"],
        "pains": ["Không hợp nếu bạn muốn tiền về ngay ngày đầu hay bỏ cuộc khi mẫu bị loại. Hợp nếu bạn chịu học, chịu sửa.",
                  "Vẫn phải học, phải làm, phải sửa. Nhưng chịu làm thì tụi tui lo phần còn lại."],
    },
    "Cuối năm cần tiền Tết": {
        "hooks": ["Sắp Tết rồi mà ví vẫn mỏng như lá lúa hả mấy bà",
                  "Tết này về quê bị hỏi lương tháng bao nhiêu thì trả lời sao mấy bà =)))"],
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

CTAS = ['Ai muốn thử cmt "MẪU" tui gửi hướng dẫn nha', 'Muốn biết cụ thể thì cmt "MẪU", tui nhắn riêng nha',
        'Thấy mình hợp thì cmt "MẪU" nha', 'Cmt "MẪU" là tui nhắn liền nha',
        'Chịu học thật thì cmt "MẪU" nha', 'Còn thắc mắc gì cứ cmt "MẪU", tui trả lời hết nha']


# ---------------------------------------------------------------- công thức B: khoe ngắn
# Học cấu trúc từ @minhminh_0196: cảm thán -> kết quả -> câu đùa phóng đại -> kêu gọi nhẹ (hoặc không).
# Bài này phải đi kèm ảnh chụp Trung tâm phần thưởng thật. Không ghi con số: muốn ghi số thật thì tự gõ
# khi đã gắn ảnh thu nhập (tool chặn số tiền ở bài không có ảnh).
SHORT_STYLES = {
    "Khoe ngắn": {
        "openers": ["Luỵ CapCut thật rồi chứ không đùa =))", "Mỗi ngày mở app ra là thấy tiền nhảy, ghiền ghê =))",
                    "Ai bảo làm mẫu CapCut hết thời đâu :))", "Sáng ngủ dậy việc đầu tiên là mở CapCut xem mẫu chạy tới đâu =))",
                    "Tuần này mẫu chạy ngon quá mấy bà ơi :))", "Nhìn trung tâm phần thưởng mà cười một mình nãy giờ =))",
                    "Làm mẫu CapCut đúng là không có điểm dừng :))", "Hôm nay lại là một ngày luỵ CapCut =))",
                    "Mấy bà ơi tui nghiện làm mẫu thật rồi :))", "Mở mắt ra là check mẫu, quen tay luôn rồi =))",
                    "Ai còn nghĩ làm mẫu CapCut là chuyện xa vời thì nhìn đây nè :))", "Đúng là ở nhà làm mẫu cũng vui ghê =))"],
        "results": ["Mẫu làm từ tuần trước giờ vẫn có người dùng đều đều", "Tối rảnh làm vài mẫu mà ngày nào cũng có tiền về thêm",
                    "Tiền cứ update mỗi ngày, nhìn mà có động lực ghê", "Mẫu nào cũng có người bấm dùng, sướng gì đâu",
                    "Không lên hình, không bán hàng, chỉ ngồi làm mẫu thôi đó", "Mẫu AI làm có mười mấy phút mà vẫn có người dùng",
                    "Mẫu cũ đăng lâu rồi giờ vẫn còn người bấm dùng", "Làm trên điện thoại thôi chứ không cần máy xịn gì đâu"],
        "jokes": ["Cứ đà này chắc tui đóng khung app CapCut treo đầu giường :))", "Có khi nghỉ đi làm, ở nhà làm mẫu full time luôn quá =))",
                  "Mẹ tui hỏi suốt ngày ôm điện thoại làm gì, giờ thì hết hỏi rồi =))", "Chắc phải đổi tên thành Thánh làm mẫu luôn quá :))",
                  "Người ta luỵ tình, tui luỵ CapCut =))", "Đi ngủ cũng mơ thấy keyframe luôn rồi mấy bà ơi :))",
                  "Bạn bè rủ đi chơi mà tui chỉ muốn ở nhà làm mẫu =))", "Chắc phải in hình logo CapCut lên áo mặc đi chơi quá :))"],
        "ctas": ["", "", "Ai hỏi cách làm thì cmt nha, tui chỉ free", 'Mấy bà muốn làm thử thì cmt "MẪU" nha',
                 "Nhóm hướng dẫn tui để ở tiểu sử, vô lấy free nha", "Hỏi nhiều quá nên ai cần thì cmt, tui nhắn riêng"],
    },
    "Tổng kết tuần": {
        "openers": ["Đến hẹn lại lên nha mấy bà =))", "Tổng kết tuần như đã hứa nè mấy bà :))", "Lại là bài tổng kết tuần đây mấy ní =))"],
        "results": ["Tuần này tui đăng thêm mấy mẫu lên CapCut, mẫu nào cũng có người dùng", "Tuần rồi làm mẫu buổi tối thôi mà kết quả ngon vãi",
                    "Tuần này mẫu AI chạy tốt hơn hẳn tuần trước luôn", "Đăng mẫu đều tay cả tuần, nhìn kết quả mà mát lòng"],
        "jokes": ["Tuần sau quyết đăng nhiều hơn nữa, ai cản tui hông :))", "Cứ đà này cuối năm khỏi lo tiền Tết luôn =))",
                  "Ghiền làm mẫu tới mức cuối tuần cũng không muốn đi chơi =))"],
        "ctas": ["Nhiều bà hỏi cách làm quá nên tui gom vô nhóm rồi, cmt \"MẪU\" tui gửi nha",
                 "Bây kêu chỉ nhiều quá nên ai cần thì cmt, tui gửi hướng dẫn free", "Link nhóm tui để ở tiểu sử nha, vô lấy free"],
    },
}


def generate_short(style, tries=40):
    s = SHORT_STYLES[style]
    for _ in range(tries):
        lines = [random.choice(s["openers"]), random.choice(s["results"])]
        if style == "Tổng kết tuần" or random.random() < 0.8:
            lines.append(random.choice(s["jokes"]))
        cta = random.choice(s["ctas"])
        if cta:
            lines.append(cta)
        text = "\n".join(lines)
        if not problems(text) and 80 <= len(text) <= 300:
            return style, text
    return None


STYLES = ["Bài tuyển dài"] + list(SHORT_STYLES)


def generate(angle=None, tries=40, style=None):
    """Trả về (góc bài, caption) đạt luật. Bài tuyển dài 380-495 ký tự; bài khoe ngắn 80-300 ký tự."""
    if style in SHORT_STYLES:
        return generate_short(style)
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
            return name, text
        if len(text) <= MAX_CHARS - 5 and (best is None or len(text) > len(best[1])):
            best = (name, text)
    return best
