#!/usr/bin/env python3
"""Đăng caption tuyển creator CapCut lên Threads qua Threads Publishing API chính thức.

- Caption lấy từ 02_Caption_tuyen_creator.md, xoay vòng, ưu tiên bài chưa đăng.
- Không nhận / không lưu mật khẩu tài khoản. Token đọc từ biến môi trường
  THREADS_ACCESS_TOKEN hoặc file token.txt cạnh file này.
- Mặc định là DRY-RUN (chỉ in ra, không đăng). Thêm --publish mới đăng thật.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

HERE = pathlib.Path(__file__).resolve().parent
CAPTION_FILE = HERE.parent / "02_Caption_tuyen_creator.md"
LOG_FILE = HERE / "posted_log.json"
TOKEN_FILE = HERE / "token.txt"      # dán token vào đây để chạy theo lịch
RUN_LOG = HERE / "run_log.txt"
API = "https://graph.threads.net/v1.0"
MAX_CHARS = 500          # giới hạn ký tự mỗi bài Threads
MAX_PER_DAY = 5          # tự chặn để tránh bị coi là spam
MIN_GAP_MINUTES = 60     # 2 bài đăng thật phải cách nhau ít nhất 60 phút
LOW_STOCK = 10           # cảnh báo khi số bài chưa đăng còn ít hơn mức này
PUBLISH_WAIT = 30        # Meta khuyến nghị chờ trước khi publish container

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]")
MONEY_RE = re.compile(r"\d[\d.,]*\s*(k|tr|triệu|trieu|đ|vnđ|vnd|usd|\$|đô)\b", re.IGNORECASE)


def read_token_file():
    """Đọc token từ token.txt (dòng đầu tiên không bắt đầu bằng #)."""
    if not TOKEN_FILE.exists():
        return None
    for line in TOKEN_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return None


def load_captions(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    caps = []
    for block in re.split(r"\n### ", text)[1:]:
        title, _, body = block.partition("\n")
        body = body.split("\n---")[0].strip()
        if body:
            caps.append({"title": title.strip(), "text": body})
    return caps


def problems(text: str):
    """Các lỗi khiến caption không được đăng (rỗng nếu đạt)."""
    errs = []
    if len(text) > MAX_CHARS:
        errs.append(f"dài {len(text)} ký tự, quá {MAX_CHARS}")
    if "[" in text or "]" in text:
        errs.append("còn chỗ trống [...] chưa điền")
    if EMOJI_RE.search(text):
        errs.append("có emoji")
    if MONEY_RE.search(text):
        errs.append("có con số thu nhập cụ thể")
    return errs


def load_log():
    if LOG_FILE.exists():
        entries = json.loads(LOG_FILE.read_text(encoding="utf-8"))
        return [e for e in entries if not e.get("dry_run")]
    return []


def save_log(entries):
    LOG_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


def pick_next(caps, log):
    """Chọn bài chưa đăng trước (theo thứ tự trong file), hết thì bài đăng lâu nhất."""
    last_used = {}
    for e in log:
        last_used[e["title"]] = e["time"]
    return min(caps, key=lambda c: last_used.get(c["title"], ""))


def api_post(url, params):
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Lỗi API {e.code}: {e.read().decode('utf-8', 'replace')}")


def api_get_me(token):
    """Lấy id và username của tài khoản sở hữu token."""
    url = f"{API}/me?" + urllib.parse.urlencode({"fields": "id,username", "access_token": token})
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Token không hợp lệ hoặc đã hết hạn ({e.code}): "
                         f"{e.read().decode('utf-8', 'replace')}")


def publish(text, token, user_id):
    # Bước 1: tạo container bài viết
    c = api_post(f"{API}/{user_id}/threads",
                 {"media_type": "TEXT", "text": text, "access_token": token})
    time.sleep(PUBLISH_WAIT)
    # Bước 2: đăng container
    return api_post(f"{API}/{user_id}/threads_publish",
                    {"creation_id": c["id"], "access_token": token})


def main():
    ap = argparse.ArgumentParser(description="Đăng caption tuyển creator lên Threads")
    ap.add_argument("--count", type=int, default=1, help="số bài muốn đăng/in ra")
    ap.add_argument("--gap", type=int, default=3600, help="giây chờ giữa 2 bài (mặc định 1 giờ)")
    ap.add_argument("--publish", action="store_true", help="đăng thật (mặc định: dry-run)")
    ap.add_argument("--check", action="store_true", help="chỉ kiểm tra token, không đăng gì")
    ap.add_argument("--status", action="store_true", help="xem còn bao nhiêu bài chưa đăng")
    ap.add_argument("--log", action="store_true", help="ghi kết quả vào run_log.txt (dùng khi chạy theo lịch)")
    args = ap.parse_args()

    if args.log:
        f = open(RUN_LOG, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = f
        print(f"\n----- {dt.datetime.now().isoformat(timespec='seconds')} -----")

    token = os.environ.get("THREADS_ACCESS_TOKEN") or read_token_file()
    user_id = os.environ.get("THREADS_USER_ID")

    if args.check:
        if not token:
            raise SystemExit("Chưa có token: dán token vào tool\\token.txt.")
        me = api_get_me(token)
        print(f"Token hợp lệ. Tài khoản: @{me.get('username')} (user ID: {me.get('id')})")
        return

    caps = []
    for c in load_captions(CAPTION_FILE):
        errs = problems(c["text"])
        if errs:
            print(f"Bỏ qua {c['title']}: {'; '.join(errs)}")
        else:
            caps.append(c)
    if not caps:
        raise SystemExit(f"Không có caption nào hợp lệ trong {CAPTION_FILE}")

    log = load_log()
    posted_titles = {e["title"] for e in log}
    unposted = [c for c in caps if c["title"] not in posted_titles]
    if args.status:
        print(f"Tổng {len(caps)} caption hợp lệ, đã đăng {len(caps) - len(unposted)}, "
              f"còn {len(unposted)} bài chưa đăng.")
        return
    if len(unposted) < LOW_STOCK:
        print(f"CẢNH BÁO: chỉ còn {len(unposted)} bài chưa đăng. Nhắn Claude viết thêm đợt mới, "
              "nếu không tool sẽ đăng lặp lại bài cũ.")

    today = dt.date.today().isoformat()
    done_today = sum(1 for e in log if e["time"].startswith(today))
    if args.publish and done_today + args.count > MAX_PER_DAY:
        raise SystemExit(f"Hôm nay đã đăng {done_today} bài, giới hạn {MAX_PER_DAY}/ngày.")

    if args.publish and log:
        mins = (dt.datetime.now() - dt.datetime.fromisoformat(log[-1]["time"])).total_seconds() / 60
        if mins < MIN_GAP_MINUTES:
            raise SystemExit(f"Bài gần nhất mới đăng {int(mins)} phút trước, "
                             f"cần cách ít nhất {MIN_GAP_MINUTES} phút.")

    if args.publish:
        if not token:
            raise SystemExit("Chưa có token: dán token vào tool\\token.txt.")
        if not user_id:
            me = api_get_me(token)
            user_id = me["id"]
            print(f"Đăng bằng tài khoản @{me.get('username')}")

    for i in range(args.count):
        cap = pick_next(caps, log)
        now = dt.datetime.now().isoformat(timespec="seconds")
        print(f"\n=== Bài {i + 1}/{args.count}: {cap['title']} ({len(cap['text'])} ký tự) ===")
        print(cap["text"])

        if not args.publish:
            # Dry-run: chỉ xoay vòng trong bộ nhớ, không ghi vào lịch sử đăng
            print("\n[DRY-RUN] Chưa đăng. Thêm --publish để đăng thật.")
            log.append({"title": cap["title"], "time": now, "dry_run": True})
        else:
            res = publish(cap["text"], token, user_id)
            print(f"\n[ĐÃ ĐĂNG] id: {res.get('id')}")
            log.append({"title": cap["title"], "time": now, "id": res.get("id")})
            save_log([e for e in log if not e.get("dry_run")])

        if args.publish and i < args.count - 1:
            print(f"Chờ {args.gap} giây trước bài tiếp theo...")
            time.sleep(args.gap)


if __name__ == "__main__":
    main()
