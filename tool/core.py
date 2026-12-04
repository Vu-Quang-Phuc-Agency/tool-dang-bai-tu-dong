"""Phần lõi dùng chung cho web app và lịch tự đăng: dữ liệu, nhiều tài khoản Threads, ảnh, giới hạn đăng."""
import datetime as dt
import io
import json
import os
import pathlib
import random
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = pathlib.Path(__file__).resolve().parent
# Thư mục dữ liệu chỉnh được bằng biến môi trường (dùng khi đóng gói Docker/npm/Maven); mặc định là thư mục tool
DATA_DIR = pathlib.Path(os.environ.get("THREADS_STUDIO_DATA_DIR") or HERE).expanduser().resolve()
DB_FILE = DATA_DIR / "data.db"
TOKEN_FILE = DATA_DIR / "token.txt"
IMAGE_DIR = DATA_DIR / "kho_anh"
IMGBB_KEY_FILE = DATA_DIR / "imgbb_key.txt"
OLD_LOG = DATA_DIR / "posted_log.json"
CAPTION_FILE = pathlib.Path(
    os.environ.get("THREADS_STUDIO_CAPTION_FILE") or (HERE.parent / "02_Caption_tuyen_creator.md")
).expanduser().resolve()
VIDEO_DIR = DATA_DIR / "kho_video"
VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v"}
PLATFORMS = ("threads", "facebook", "youtube", "tiktok")

API = "https://graph.threads.net/v1.0"
LITTERBOX = "https://litterbox.catbox.moe/resources/internals/api.php"
MAX_CHARS = 500
MAX_IMAGES = 10
LIMIT_KEYS = ("per_hour", "per_day", "min_gap", "auto_mode")
DEFAULT_SETTINGS = {"per_hour": 5, "per_day": 120, "min_gap": 10, "auto_mode": 1}   # tài khoản chính cũ
NEW_ACCOUNT_SETTINGS = {"per_hour": 2, "per_day": 30, "min_gap": 20, "auto_mode": 1}  # tài khoản thêm mới
API_DAILY_CAP = 250   # giới hạn của chính Threads API, tính riêng cho từng tài khoản

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]")
MONEY_RE = re.compile(r"\d[\d.,]*\s*(k|tr|triệu|trieu|đ|vnđ|vnd|usd|đô)\b|\d[\d.,]*\s*\$|\$\s*\d",
                      re.IGNORECASE)

IMAGE_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_DIR.mkdir(parents=True, exist_ok=True)


class PostError(Exception):
    pass


# ---------------------------------------------------------------- dữ liệu

def db():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        text TEXT NOT NULL,
        angle TEXT DEFAULT '',
        image TEXT DEFAULT '',                     -- tên các ảnh trong kho, ngăn bằng |
        status TEXT NOT NULL DEFAULT 'draft',      -- draft | approved | posted | failed
        created_at TEXT, approved_at TEXT, posted_at TEXT,
        thread_id TEXT DEFAULT '', permalink TEXT DEFAULT '',
        views INTEGER, likes INTEGER, replies INTEGER, reposts INTEGER, quotes INTEGER,
        metrics_at TEXT, error TEXT DEFAULT '')""")
    con.execute("""CREATE TABLE IF NOT EXISTS images (
        name TEXT PRIMARY KEY, public_url TEXT DEFAULT '', added_at TEXT)""")
    con.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    con.execute("""CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        label TEXT DEFAULT '', username TEXT DEFAULT '', threads_user_id TEXT DEFAULT '',
        token TEXT NOT NULL, enabled INTEGER DEFAULT 1,
        per_hour INTEGER, per_day INTEGER, min_gap INTEGER, auto_mode INTEGER,
        created_at TEXT, error TEXT DEFAULT '')""")
    con.execute("""CREATE TABLE IF NOT EXISTS post_targets (
        post_id INTEGER NOT NULL,
        platform TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        external_id TEXT DEFAULT '', permalink TEXT DEFAULT '',
        error TEXT DEFAULT '', posted_at TEXT,
        PRIMARY KEY (post_id, platform))""")
    cols = {r["name"] for r in con.execute("PRAGMA table_info(posts)")}
    if "account_id" not in cols:
        con.execute("ALTER TABLE posts ADD COLUMN account_id INTEGER DEFAULT 1")
    if "targets" not in cols:
        con.execute("ALTER TABLE posts ADD COLUMN targets TEXT DEFAULT 'threads'")
    if "video" not in cols:
        con.execute("ALTER TABLE posts ADD COLUMN video TEXT DEFAULT ''")
    con.commit()
    return con


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def split_images(value):
    return [x for x in (value or "").split("|") if x]


def existing_images(names):
    """Chỉ giữ ảnh còn nằm trong kho (file còn trên máy)."""
    return [n for n in names if (IMAGE_DIR / n).is_file()]


def split_targets(value):
    names = [x for x in (value or "").split("|") if x]
    return [x for x in names if x in PLATFORMS]


def clean_targets(values):
    """Chuẩn hoá danh sách nền tảng, mặc định Threads."""
    if isinstance(values, str):
        values = values.split("|")
    out = []
    for v in values or []:
        if v in PLATFORMS and v not in out:
            out.append(v)
    return out or ["threads"]


def target_problems(targets, video):
    errs = []
    if not targets:
        errs.append("chưa chọn nền tảng đăng")
    need_video = any(t in ("youtube", "tiktok") for t in targets)
    if need_video:
        if not video:
            errs.append("YouTube/TikTok cần video, chọn video trong kho trước")
        elif not (VIDEO_DIR / video).is_file():
            errs.append("video đã chọn không còn trong kho")
    return errs


def list_videos():
    items = []
    for p in VIDEO_DIR.iterdir():
        if p.is_file() and p.suffix.lower() in VIDEO_EXT:
            st = p.stat()
            items.append({"name": p.name, "size": st.st_size,
                          "added_at": dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")})
    items.sort(key=lambda x: x["added_at"], reverse=True)
    return items


def existing_videos(names):
    return [n for n in names if (VIDEO_DIR / n).is_file()]


def read_token():
    """Token Threads của tài khoản chính (platforms.py dùng để biết Threads đã cấu hình chưa)."""
    try:
        accs = [a for a in list_accounts(include_token=True) if a.get("token")]
    except Exception:
        accs = []
    return accs[0]["token"] if accs else read_token_file()


def read_token_file():
    if not TOKEN_FILE.exists():
        return None
    for line in TOKEN_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return None


# ---------------------------------------------------------------- tài khoản

def ensure_default_account():
    """Lần đầu chạy bản nhiều tài khoản: chuyển token trong token.txt và giới hạn cũ thành tài khoản số 1."""
    con = db()
    if con.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]:
        return
    token = read_token_file()
    if not token:
        return
    s = dict(DEFAULT_SETTINGS)
    for r in con.execute("SELECT key, value FROM settings"):
        if r["key"] in s:
            s[r["key"]] = int(r["value"])
    con.execute("INSERT INTO accounts (id, label, token, enabled, per_hour, per_day, min_gap, auto_mode, created_at) "
                "VALUES (1, 'Tài khoản chính', ?, 1, ?, ?, ?, ?, ?)",
                (token, s["per_hour"], s["per_day"], s["min_gap"], s["auto_mode"], now()))
    con.execute("UPDATE posts SET account_id=1 WHERE account_id IS NULL")
    con.commit()
    try:
        info = me(token)
        con.execute("UPDATE accounts SET username=?, threads_user_id=? WHERE id=1", (info["username"], info["id"]))
        con.commit()
    except PostError:
        pass


def list_accounts(include_token=False):
    ensure_default_account()
    rows = [dict(r) for r in db().execute("SELECT * FROM accounts ORDER BY id")]
    if not include_token:
        for r in rows:
            r.pop("token", None)
    return rows


def get_account(aid):
    ensure_default_account()
    r = db().execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
    if not r:
        raise PostError("Không tìm thấy tài khoản này. Thêm tài khoản ở tab Tài khoản.")
    return dict(r)


def default_account_id():
    accs = list_accounts()
    if not accs:
        raise PostError("Chưa có tài khoản Threads nào. Vào tab Tài khoản để thêm token.")
    return accs[0]["id"]


def add_account(label, token):
    token = (token or "").strip()
    if not token:
        raise PostError("Chưa dán token.")
    info = me(token)       # kiểm tra token có dùng được không
    con = db()
    if con.execute("SELECT 1 FROM accounts WHERE threads_user_id=? OR username=?",
                   (info["id"], info["username"])).fetchone():
        raise PostError(f"Tài khoản @{info['username']} đã có trong tool. Muốn đổi token thì sửa ở dòng của tài khoản đó.")
    s = NEW_ACCOUNT_SETTINGS
    cur = con.execute("INSERT INTO accounts (label, username, threads_user_id, token, enabled, per_hour, per_day, "
                      "min_gap, auto_mode, created_at) VALUES (?,?,?,?,1,?,?,?,?,?)",
                      ((label or "").strip() or info["username"], info["username"], info["id"], token,
                       s["per_hour"], s["per_day"], s["min_gap"], s["auto_mode"], now()))
    con.commit()
    return cur.lastrowid


def update_account(aid, values):
    acc = get_account(aid)
    con = db()
    if "token" in values and (values["token"] or "").strip():
        token = values["token"].strip()
        info = me(token)
        if acc["threads_user_id"] and info["id"] != acc["threads_user_id"]:
            raise PostError(f"Token này là của @{info['username']}, không phải @{acc['username']}.")
        con.execute("UPDATE accounts SET token=?, username=?, threads_user_id=?, error='' WHERE id=?",
                    (token, info["username"], info["id"], aid))
    if "label" in values:
        con.execute("UPDATE accounts SET label=? WHERE id=?", ((values["label"] or "").strip(), aid))
    if "enabled" in values:
        con.execute("UPDATE accounts SET enabled=? WHERE id=?", (1 if values["enabled"] else 0, aid))
    con.commit()
    if any(k in values for k in LIMIT_KEYS):
        save_settings(aid, values)


def delete_account(aid):
    get_account(aid)
    con = db()
    con.execute("DELETE FROM posts WHERE account_id=? AND status IN ('draft','approved','failed')", (aid,))
    con.execute("DELETE FROM accounts WHERE id=?", (aid,))
    con.commit()


def get_settings(aid=None):
    acc = get_account(aid or default_account_id())
    return {k: int(acc[k] if acc[k] is not None else DEFAULT_SETTINGS[k]) for k in LIMIT_KEYS}


def save_settings(aid, values):
    s = get_settings(aid)
    for k in LIMIT_KEYS:
        if k in values:
            v = int(values[k])
            if v < 0:
                raise PostError("Giá trị không được âm.")
            s[k] = v
    if s["per_hour"] < 1 or s["per_day"] < 1:
        raise PostError("Số bài mỗi giờ và mỗi ngày phải từ 1 trở lên.")
    s["auto_mode"] = 1 if s["auto_mode"] else 0
    if s["per_day"] > API_DAILY_CAP:
        raise PostError(f"Threads API chỉ cho tối đa {API_DAILY_CAP} bài/ngày cho mỗi tài khoản.")
    con = db()
    con.execute("UPDATE accounts SET per_hour=?, per_day=?, min_gap=?, auto_mode=? WHERE id=?",
                (s["per_hour"], s["per_day"], s["min_gap"], s["auto_mode"], aid))
    con.commit()
    return s


def migrate_old_log():
    """Đưa bài đã đăng bằng tool cũ (posted_log.json) vào cơ sở dữ liệu, chỉ chạy một lần."""
    if not OLD_LOG.exists():
        return
    con = db()
    if con.execute("SELECT COUNT(*) FROM posts").fetchone()[0]:
        return
    caps = {c["title"]: c["text"] for c in load_bank()}
    for e in json.loads(OLD_LOG.read_text(encoding="utf-8")):
        if e.get("dry_run") or not e.get("id"):
            continue
        con.execute("INSERT INTO posts (text, angle, status, created_at, posted_at, thread_id, account_id) "
                    "VALUES (?,?,?,?,?,?,1)",
                    (e.get("text") or caps.get(e["title"], e["title"]), e["title"], "posted",
                     e["time"], e["time"], e["id"]))
    con.commit()


# ---------------------------------------------------------------- caption

def load_bank():
    """Caption viết sẵn trong 02_Caption_tuyen_creator.md."""
    if not CAPTION_FILE.exists():
        return []
    caps = []
    for block in re.split(r"\n### ", CAPTION_FILE.read_text(encoding="utf-8"))[1:]:
        title, _, body = block.partition("\n")
        body = body.split("\n---")[0].strip()
        if body and not problems(body):
            caps.append({"title": title.strip(), "text": body})
    return caps


def problems(text: str, has_images: bool = False):
    """Lỗi chặn đăng. Số tiền cụ thể chỉ được phép khi bài có gắn ảnh (ảnh chụp thu nhập thật làm bằng chứng)."""
    errs = []
    if not text.strip():
        errs.append("bài trống")
    if len(text) > MAX_CHARS:
        errs.append(f"dài {len(text)} ký tự, Threads giới hạn {MAX_CHARS}")
    if "[" in text or "]" in text:
        errs.append("còn chỗ trống [...] chưa điền")
    if EMOJI_RE.search(text):
        errs.append("có emoji")
    if MONEY_RE.search(text) and not has_images:
        errs.append("có con số thu nhập cụ thể mà chưa gắn ảnh chụp thu nhập thật làm bằng chứng")
    return errs


def bank_pick():
    """Lấy bài viết sẵn chưa từng dùng ở bất kỳ tài khoản nào, theo thứ tự trong file."""
    used = {r["text"] for r in db().execute("SELECT text FROM posts")}
    fresh = [c for c in load_bank() if c["text"] not in used]
    return fresh[0] if fresh else None


IMAGE_FILE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}


def sync_images():
    """Ảnh chép thẳng vào thư mục kho_anh cũng được đưa vào kho; ảnh đã bị xoá khỏi thư mục thì bỏ ra."""
    con = db()
    on_disk = {p.name for p in IMAGE_DIR.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_FILE_EXT}
    in_db = {r["name"] for r in con.execute("SELECT name FROM images")}
    for n in on_disk - in_db:
        con.execute("INSERT INTO images (name, public_url, added_at) VALUES (?,?,?)", (n, "", now()))
    for n in in_db - on_disk:
        con.execute("DELETE FROM images WHERE name=?", (n,))
    con.commit()


def random_images(k=None):
    names = existing_images([r["name"] for r in db().execute("SELECT name FROM images")])
    if not names:
        return []
    k = k or random.choice([1, 2])
    return random.sample(names, min(k, len(names)))


# ---------------------------------------------------------------- ảnh

def prepare_image(path: pathlib.Path) -> bytes:
    """Đổi ảnh sang JPEG, cạnh dài tối đa 1920px, để Threads nhận được (JPEG/PNG, tối đa 8MB)."""
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.convert("RGBA").split()[-1])
            im = bg
        im = im.convert("RGB")
        im.thumbnail((1920, 1920))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        return buf.getvalue()


IMGBB_API = "https://api.imgbb.com/1/upload"


def read_imgbb_key():
    if not IMGBB_KEY_FILE.exists():
        return None
    for line in IMGBB_KEY_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return None


def upload_imgbb(data: bytes, key: str, name: str) -> str:
    """Tải ảnh lên ImgBB, tự xoá sau 1 ngày. Trả về link ảnh trực tiếp."""
    import base64
    body = urllib.parse.urlencode({"image": base64.b64encode(data).decode(), "name": name}).encode()
    url = IMGBB_API + "?" + urllib.parse.urlencode({"key": key, "expiration": 86400})
    req = urllib.request.Request(url, data=body, method="POST", headers={"User-Agent": "ThreadsStudio/1.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.loads(r.read().decode("utf-8"))
            link = (res.get("data") or {}).get("url", "")
            if res.get("success") and link.startswith("https://"):
                return link
            last = str(res)[:200]
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
            if e.code in (400, 401, 403):   # key sai hoặc ảnh bị từ chối thì thử lại cũng vô ích
                break
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(3 * (attempt + 1))
    raise PostError(f"Không tải được ảnh {name} lên ImgBB: {last}")


def upload_temp(path: pathlib.Path) -> str:
    """Đưa ảnh lên chỗ trung gian để Threads có link công khai mà tải về.
    Có key ImgBB (imgbb_key.txt) thì dùng ImgBB; chưa có thì dùng Litterbox."""
    key = read_imgbb_key()
    if key:
        return upload_imgbb(prepare_image(path), key, path.stem[:60])
    data = prepare_image(path)
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in (("reqtype", "fileupload"), ("time", "24h")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="fileToUpload"; '
                 f'filename="{uuid.uuid4().hex[:12]}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode())
    body = b"".join(parts) + data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(LITTERBOX, data=body, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "ThreadsStudio/1.0"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                url = r.read().decode("utf-8", "replace").strip()
            if url.startswith("https://"):
                return url
            last = url[:200]
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(3 * (attempt + 1))
    raise PostError(f"Không tải được ảnh {path.name} lên Litterbox để lấy link: {last}")


# ---------------------------------------------------------------- Threads API

def _call(method, path, params, token):
    if not token:
        raise PostError("Tài khoản chưa có token.")
    params = dict(params, access_token=token)
    url = f"{API}/{path}"
    try:
        if method == "GET":
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
        else:
            req = urllib.request.Request(url, data=urllib.parse.urlencode(params).encode(), method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = body
        raise PostError(f"Threads báo lỗi ({e.code}): {msg}")
    except urllib.error.URLError as e:
        raise PostError(f"Không kết nối được Threads: {e.reason}")


def me(token):
    return _call("GET", "me", {"fields": "id,username"}, token)


def wait_ready(container_id, token, timeout=120):
    """Chờ Threads xử lý xong container (ảnh cần vài giây để tải về)."""
    start = time.time()
    time.sleep(3)
    while True:
        info = _call("GET", container_id, {"fields": "status,error_message"}, token)
        status = info.get("status")
        if status in ("FINISHED", "PUBLISHED"):
            return
        if status in ("ERROR", "EXPIRED"):
            raise PostError(f"Threads không xử lý được bài: {info.get('error_message') or status}")
        if time.time() - start > timeout:
            raise PostError("Threads xử lý bài quá lâu, thử đăng lại sau.")
        time.sleep(5)


def check_limits(aid):
    s = get_settings(aid)
    con = db()
    who = f"@{get_account(aid)['username'] or aid}"
    n_day = con.execute("SELECT COUNT(*) FROM posts WHERE account_id=? AND status='posted' AND posted_at LIKE ?",
                        (aid, dt.date.today().isoformat() + "%")).fetchone()[0]
    if n_day >= min(s["per_day"], API_DAILY_CAP):
        raise PostError(f"{who}: hôm nay đã đăng {n_day} bài, chạm giới hạn {s['per_day']} bài/ngày.")
    hour_ago = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
    n_hour = con.execute("SELECT COUNT(*) FROM posts WHERE account_id=? AND status='posted' AND posted_at > ?",
                         (aid, hour_ago)).fetchone()[0]
    if n_hour >= s["per_hour"]:
        raise PostError(f"{who}: đã đăng {n_hour} bài trong 60 phút qua, chạm giới hạn {s['per_hour']} bài/giờ.")
    last = con.execute("SELECT posted_at FROM posts WHERE account_id=? AND status='posted' "
                       "ORDER BY posted_at DESC LIMIT 1", (aid,)).fetchone()
    if last and s["min_gap"]:
        mins = (dt.datetime.now() - dt.datetime.fromisoformat(last[0])).total_seconds() / 60
        if mins < s["min_gap"]:
            raise PostError(f"{who}: bài gần nhất mới đăng {int(mins)} phút trước, "
                            f"cần cách ít nhất {s['min_gap']} phút.")


def publish_post(post_id):
    """Đăng một bài lên Threads bằng tài khoản của bài (chữ, 1 ảnh, hoặc album). Trả về permalink."""
    con = db()
    p = con.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not p:
        raise PostError("Không tìm thấy bài.")
    if p["status"] == "posted":
        raise PostError("Bài này đã đăng rồi.")
    acc = get_account(p["account_id"] or default_account_id())
    if not acc["enabled"]:
        raise PostError(f"Tài khoản @{acc['username']} đang tạm tắt.")
    token = acc["token"]
    images = existing_images(split_images(p["image"]))[:MAX_IMAGES]
    errs = problems(p["text"], bool(images))
    if errs:
        raise PostError("Bài chưa đạt: " + "; ".join(errs))
    check_limits(acc["id"])
    user_id = acc["threads_user_id"] or me(token)["id"]

    # Ảnh nào tải lên không được thì bỏ ảnh đó; không tải được ảnh nào thì đăng dạng chữ,
    # để lịch không bị kẹt mỗi khi chỗ lưu ảnh trục trặc.
    urls, kept = [], []
    for n in images:
        try:
            urls.append(upload_temp(IMAGE_DIR / n))
            kept.append(n)
        except PostError as e:
            print(f"Cảnh báo: bỏ ảnh {n} vì {e}")
    if images and not urls:
        print("Cảnh báo: không tải được ảnh nào, bài được đăng dạng chữ.")
    images = kept

    try:
        if not urls:
            c = _call("POST", f"{user_id}/threads", {"media_type": "TEXT", "text": p["text"]}, token)
        elif len(urls) == 1:
            c = _call("POST", f"{user_id}/threads",
                      {"media_type": "IMAGE", "image_url": urls[0], "text": p["text"]}, token)
        else:
            children = []
            for u in urls:
                item = _call("POST", f"{user_id}/threads",
                             {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true"}, token)
                wait_ready(item["id"], token)
                children.append(item["id"])
            c = _call("POST", f"{user_id}/threads",
                      {"media_type": "CAROUSEL", "children": ",".join(children), "text": p["text"]}, token)
        wait_ready(c["id"], token)
        res = _call("POST", f"{user_id}/threads_publish", {"creation_id": c["id"]}, token)
    except PostError as e:
        con.execute("UPDATE posts SET status='failed', error=? WHERE id=?", (str(e), post_id))
        con.commit()
        raise

    permalink = ""
    try:
        permalink = _call("GET", res["id"], {"fields": "permalink"}, token).get("permalink", "")
    except PostError:
        pass
    con.execute("UPDATE posts SET status='posted', posted_at=?, thread_id=?, permalink=?, image=?, error='' "
                "WHERE id=?", (now(), res["id"], permalink, "|".join(images), post_id))
    con.commit()
    return permalink


def refresh_metrics(aid=None):
    """Lấy lượt xem, tim, trả lời... của các bài đã đăng. Cần quyền threads_manage_insights."""
    con = db()
    tokens = {a["id"]: a["token"] for a in list_accounts(include_token=True)}
    q = "SELECT id, thread_id, permalink, account_id FROM posts WHERE status='posted' AND thread_id != ''"
    rows = con.execute(q + (" AND account_id=?" if aid else ""), ((aid,) if aid else ())).fetchall()
    updated = 0
    for r in rows:
        token = tokens.get(r["account_id"])
        if not token:
            continue
        if not r["permalink"]:
            try:
                link = _call("GET", r["thread_id"], {"fields": "permalink"}, token).get("permalink", "")
                con.execute("UPDATE posts SET permalink=? WHERE id=?", (link, r["id"]))
            except PostError:
                pass
        try:
            data = _call("GET", f"{r['thread_id']}/insights",
                         {"metric": "views,likes,replies,reposts,quotes"}, token)
        except PostError as e:
            con.commit()
            if "permission" in str(e).lower() or "(403)" in str(e) or "(400)" in str(e):
                raise PostError("Chưa lấy được số liệu. App Meta cần bật quyền threads_manage_insights "
                                "rồi tạo lại token. Chi tiết: " + str(e))
            raise
        vals = {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in data.get("data", [])}
        con.execute("UPDATE posts SET views=?, likes=?, replies=?, reposts=?, quotes=?, metrics_at=? "
                    "WHERE id=?", (vals.get("views"), vals.get("likes"), vals.get("replies"),
                                   vals.get("reposts"), vals.get("quotes"), now(), r["id"]))
        updated += 1
    con.commit()
    return updated


def _save_target(con, post_id, platform, status, external_id="", permalink="", error=""):
    con.execute("""INSERT INTO post_targets (post_id, platform, status, external_id, permalink, error, posted_at)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(post_id, platform) DO UPDATE SET
                   status=excluded.status, external_id=excluded.external_id,
                   permalink=excluded.permalink, error=excluded.error, posted_at=excluded.posted_at""",
                (post_id, platform, status, external_id or "", permalink or "", error or "",
                 now() if status == "posted" else None))
    con.commit()


def _publish_platform(post, platform):
    if platform == "threads":
        permalink = publish_post(post["id"])   # dùng tài khoản Threads của bài
        row = db().execute("SELECT thread_id, permalink FROM posts WHERE id=?", (post["id"],)).fetchone()
        return {"id": (row["thread_id"] if row else "") or "",
                "permalink": permalink or ((row["permalink"] if row else "") or "")}
    import platforms
    return platforms.publish(platform, post)


def publish_platforms(post_id):
    """Đăng lên đúng các nền tảng đã chọn, bỏ qua nền tảng đã đăng thành công trước đó."""
    con = db()
    p = con.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not p:
        raise PostError("Không tìm thấy bài.")
    targets = split_targets(p["targets"]) or ["threads"]
    if "threads" in targets:
        check_limits(p["account_id"] or default_account_id())   # chạm giới hạn thì giữ bài trong hàng chờ
    results = {}
    for platform in targets:
        rec = con.execute("SELECT status, external_id, permalink FROM post_targets "
                          "WHERE post_id=? AND platform=?", (post_id, platform)).fetchone()
        if rec and rec["status"] == "posted":
            results[platform] = {"ok": True, "skipped": True,
                                 "id": rec["external_id"], "permalink": rec["permalink"]}
            continue
        try:
            r = _publish_platform(p, platform)
        except PostError as e:
            _save_target(con, post_id, platform, "failed", error=str(e))
            results[platform] = {"ok": False, "error": str(e)}
        except Exception as e:   # lỗi mạng/lỗi lạ vẫn ghi lại để xem
            msg = f"{type(e).__name__}: {e}"
            _save_target(con, post_id, platform, "failed", error=msg)
            results[platform] = {"ok": False, "error": msg}
        else:
            _save_target(con, post_id, platform, "posted", r.get("id", ""), r.get("permalink", ""))
            results[platform] = {"ok": True, "id": r.get("id", ""), "permalink": r.get("permalink", "")}

    errors = [f"{k}: {v.get('error', '')}" for k, v in results.items() if not v.get("ok")]
    if errors:
        con.execute("UPDATE posts SET status='failed', error=? WHERE id=?",
                    ("; ".join(errors)[:1000], post_id))
    else:
        row = con.execute("SELECT posted_at FROM posts WHERE id=?", (post_id,)).fetchone()
        con.execute("UPDATE posts SET status='posted', posted_at=?, error='' WHERE id=?",
                    ((row["posted_at"] if row else None) or now(), post_id))
    con.commit()
    return results


def post_next_approved(aid):
    """Dùng cho lịch tự đăng: đăng bài đã duyệt lâu nhất của một tài khoản lên các nền tảng đã chọn."""
    p = db().execute("SELECT id FROM posts WHERE status='approved' AND account_id=? "
                     "ORDER BY approved_at ASC, id ASC LIMIT 1", (aid,)).fetchone()
    if not p:
        return None
    results = publish_platforms(p["id"])
    if not any(r.get("ok") for r in results.values()):
        raise PostError("; ".join(f"{k}: {v.get('error', '')}"
                                  for k, v in results.items() if not v.get("ok")))
    permalink = next((r.get("permalink") for r in results.values() if r.get("permalink")), "")
    return p["id"], permalink


def _first_line(text):
    return text.strip().split("\n", 1)[0].strip().lower()


def make_auto_post(aid):
    """Tự tạo một bài mới kèm 1-2 ảnh ngẫu nhiên. Trả về (góc bài, caption, ảnh).
    Không trùng bài nào đã có ở mọi tài khoản, không lặp câu mở đầu của các bài gần nhất trên mọi tài khoản.
    Xen kẽ theo công thức: cứ 3 bài thì 2 bài khoe ngắn, 1 bài tuyển dài (ưu tiên kho bài viết sẵn)."""
    import generator
    con = db()
    rows = con.execute("SELECT text, angle, account_id FROM posts ORDER BY id DESC").fetchall()
    n_acc = max(1, con.execute("SELECT COUNT(*) FROM accounts WHERE enabled=1").fetchone()[0])
    used_texts = {r["text"].strip() for r in rows}
    recent_openers = {_first_line(r["text"]) for r in rows[:3 + n_acc]}
    n_auto = sum(1 for r in rows if (r["angle"] or "").startswith("Tự động") and r["account_id"] == aid)
    style = ["Khoe ngắn", "Bài tuyển dài", "Khoe ngắn"][n_auto % 3]
    if style == "Khoe ngắn" and n_auto % 6 == 5:   # cứ 6 bài tự động thì có 1 bài tổng kết tuần
        style = "Tổng kết tuần"

    if style == "Bài tuyển dài":
        c = bank_pick()
        if c:
            return f"Tự động – {c['title']}", c["text"], random_images()
    for _ in range(80):
        r = generator.generate(style=style)
        if not r:
            continue
        angle, text = r
        if text.strip() in used_texts or _first_line(text) in recent_openers:
            continue
        return f"Tự động – {angle}", text, random_images()
    raise PostError("Không ghép được caption mới không trùng bài cũ. Nhắn Claude bổ sung kho câu hoặc viết thêm bài.")


def auto_post(aid):
    """Dùng cho lịch tự đăng khi hàng chờ của tài khoản trống và tài khoản đang bật Tự động đăng."""
    check_limits(aid)          # kiểm tra trước để không tạo bài thừa khi đang chạm giới hạn
    angle, text, images = make_auto_post(aid)
    con = db()
    ts = now()
    cur = con.execute("INSERT INTO posts (text, angle, image, status, created_at, approved_at, account_id) "
                      "VALUES (?,?,?,?,?,?,?)", (text, angle, "|".join(images), "approved", ts, ts, aid))
    con.commit()
    return cur.lastrowid, publish_post(cur.lastrowid)
