"""Chạy bởi Task Scheduler mỗi 12 phút:
1. Còn bài đã duyệt trong hàng chờ thì đăng bài đó trước.
2. Hàng chờ trống mà đang bật Tự động đăng thì tự tạo bài mới (kèm 1-2 ảnh ngẫu nhiên) và đăng luôn.
Kết quả ghi vào run_log.txt."""
import sys

import core

with open(core.DATA_DIR / "run_log.txt", "a", encoding="utf-8", buffering=1) as log:
    sys.stdout = sys.stderr = log
    print(f"\n----- {core.now()} -----")
    core.migrate_old_log()
    try:
        r = core.post_next_approved()
        if r is None:
            if core.get_settings()["auto_mode"]:
                r = core.auto_post()
                print(f"[TỰ ĐỘNG] đã tạo và đăng bài {r[0]}: {r[1] or '(chưa lấy được link)'}")
            else:
                print("Hàng chờ trống và đang tắt Tự động đăng, bỏ qua lượt này.")
        else:
            print(f"[ĐÃ ĐĂNG] bài đã duyệt {r[0]}: {r[1] or '(chưa lấy được link)'}")
    except core.PostError as e:
        print(f"[BỎ QUA/LỖI] {e}")
    except Exception as e:  # lỗi bất ngờ vẫn ghi lại để xem
        print(f"[LỖI KHÁC] {type(e).__name__}: {e}")
