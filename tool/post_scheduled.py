"""Chạy bởi Task Scheduler mỗi 12 phút. Với từng tài khoản đang bật, theo thứ tự:
0. Tài khoản đang tạm nghỉ hoặc ngoài giờ vàng thì bỏ qua.
1. Còn bài đã duyệt của tài khoản đó thì đăng bài đó trước.
2. Hàng chờ trống mà tài khoản đang bật Tự động đăng thì tự tạo bài mới (kèm 1-2 ảnh ngẫu nhiên) và đăng.
Mỗi tài khoản đăng tối đa 1 bài mỗi lượt, theo giới hạn riêng.
Cứ khoảng 3 giờ tự cập nhật số liệu các bài 3 ngày gần nhất (để tool tự học công thức nào hiệu quả).
Kết quả ghi vào run_log.txt."""
import datetime as dt
import sys
import time

import core

METRICS_EVERY_HOURS = 3


def refresh_metrics_if_due():
    con = core.db()
    row = con.execute("SELECT value FROM settings WHERE key='metrics_refreshed_at'").fetchone()
    if row and dt.datetime.now() - dt.datetime.fromisoformat(row["value"]) < dt.timedelta(hours=METRICS_EVERY_HOURS):
        return
    con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('metrics_refreshed_at', ?)", (core.now(),))
    con.commit()
    try:
        n = core.refresh_metrics(since_days=3)
        print(f"Đã cập nhật số liệu {n} bài trong 3 ngày gần nhất.")
    except core.PostError as e:
        print(f"[SỐ LIỆU] Chưa cập nhật được: {e}")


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
    posted_before = False
    for acc in accounts:
        who = f"@{acc['username'] or acc['id']}"
        try:
            if core.is_paused(acc):
                print(f"{who}: đang tạm nghỉ tới hết ngày {acc['paused_until']}, bỏ qua.")
                continue
            if not core.in_post_window(acc):
                print(f"{who}: ngoài giờ đăng ({acc['post_windows']}), bỏ qua.")
                continue
            if posted_before:
                time.sleep(45)   # các tài khoản không đăng cùng một lúc
            r = core.post_next_approved(acc["id"])
            if r is None:
                if acc["auto_mode"]:
                    r = core.auto_post(acc["id"])
                    print(f"{who} [TỰ ĐỘNG] đã tạo và đăng bài {r[0]}: {r[1] or '(chưa lấy được link)'}")
                else:
                    print(f"{who}: hàng chờ trống và đang tắt Tự động đăng, bỏ qua.")
                    continue
            else:
                print(f"{who} [ĐÃ ĐĂNG] bài đã duyệt {r[0]}: {r[1] or '(chưa lấy được link)'}")
            posted_before = True
        except core.PostError as e:
            print(f"{who} [BỎ QUA/LỖI] {e}")
        except Exception as e:  # lỗi bất ngờ vẫn ghi lại để xem
            print(f"{who} [LỖI KHÁC] {type(e).__name__}: {e}")
    try:
        refresh_metrics_if_due()
    except Exception as e:
        print(f"[SỐ LIỆU] [LỖI KHÁC] {type(e).__name__}: {e}")
