"""Chạy bởi Task Scheduler mỗi 12 phút. Với từng tài khoản đang bật, theo thứ tự:
1. Còn bài đã duyệt của tài khoản đó thì đăng bài đó trước.
2. Hàng chờ trống mà tài khoản đang bật Tự động đăng thì tự tạo bài mới (kèm 1-2 ảnh ngẫu nhiên) và đăng.
Mỗi tài khoản đăng tối đa 1 bài mỗi lượt, theo giới hạn riêng. Kết quả ghi vào run_log.txt."""
import sys
import time

import core

with open(core.DATA_DIR / "run_log.txt", "a", encoding="utf-8", buffering=1) as log:
    sys.stdout = sys.stderr = log
    print(f"\n----- {core.now()} -----")
    try:
        core.migrate_old_log()
        accounts = [a for a in core.list_accounts() if a["enabled"]]
    except Exception as e:
        print(f"[LỖI KHÁC] {type(e).__name__}: {e}")
        accounts = []
    if not accounts:
        print("Chưa có tài khoản nào đang bật. Thêm hoặc bật tài khoản ở tab Tài khoản.")
    for i, acc in enumerate(accounts):
        who = f"@{acc['username'] or acc['id']}"
        try:
            r = core.post_next_approved(acc["id"])
            if r is None:
                if acc["auto_mode"]:
                    r = core.auto_post(acc["id"])
                    print(f"{who} [TỰ ĐỘNG] đã tạo và đăng bài {r[0]}: {r[1] or '(chưa lấy được link)'}")
                else:
                    print(f"{who}: hàng chờ trống và đang tắt Tự động đăng, bỏ qua.")
            else:
                print(f"{who} [ĐÃ ĐĂNG] bài đã duyệt {r[0]}: {r[1] or '(chưa lấy được link)'}")
            if i < len(accounts) - 1:
                time.sleep(45)   # các tài khoản không đăng cùng một lúc
        except core.PostError as e:
            print(f"{who} [BỎ QUA/LỖI] {e}")
        except Exception as e:  # lỗi bất ngờ vẫn ghi lại để xem
            print(f"{who} [LỖI KHÁC] {type(e).__name__}: {e}")
