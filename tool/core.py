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

# Mẹo viral: hạn chế viết tắt để người đọc có thiện cảm -> tự đổi sang chữ đầy đủ
ABBREVIATIONS = {"cmt": "bình luận", "lun": "luôn", "ko": "không", "hok": "không", "dc": "được", "đc": "được",
                 "mn": "mọi người", "mng": "mọi người", "ib": "nhắn tin", "vs": "với", "bt": "bình thường"}
ABBREV_RE = re.compile(r"(?<![\w])(" + "|".join(map(re.escape, ABBREVIATIONS)) + r")(?![\w])", re.IGNORECASE)
# Câu kêu gọi tương tác lộ liễu (engagement bait) mà Threads có thể bóp: "bình luận MẪU", "thả tim để..."
BAIT_RE = re.compile(r"(bình luận|comment|cmt)[^\n]{0,12}[\"“”]\s*MẪU|[\"“]MẪU[\"”]|thả tim (để|nếu)|like (để|nếu)",
                     re.IGNORECASE)
# Câu hỏi tự nhiên thay cho "bình luận MẪU"
QUESTION_CTAS = [
    "Mấy bà đã từng thử làm mẫu CapCut chưa?",
    "Mấy bà nghĩ sao về chuyện làm mẫu để có thêm thu nhập?",
    "Có ai ở đây cũng đang tự mò làm mẫu giống tui không?",
    "Nếu được chỉ từ đầu, mấy bà có muốn thử không?",
    "Mấy bà đang kẹt ở bước nào khi làm mẫu?",
    "Ai từng như vậy thì kể tui nghe với.",
    "Theo mấy bà, học khoá edit có đáng tiền không?",
]

# Mặc định cho các cài đặt mới của từng tài khoản
DEFAULT_WINDOWS = "11:00-14:00,19:30-01:00"   # giờ vàng: trưa và 19h30 tới 1h sáng
ACCOUNT_EXTRA = {"post_windows": DEFAULT_WINDOWS, "topic_tag": "CapCut", "first_comment": "",
                 "paused_until": "", "blur_auto": 1}
THREAD_SEP = "\n---\n"   # trong ô soạn bài, các phần của chuỗi bài ngăn nhau bằng một dòng ---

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
    if "thread_parts" not in cols:   # chuỗi bài: các phần trả lời nối tiếp, lưu dạng JSON
        con.execute("ALTER TABLE posts ADD COLUMN thread_parts TEXT DEFAULT ''")
    if "spoiler" not in cols:        # làm mờ ảnh (người xem bấm vào mới thấy rõ)
        con.execute("ALTER TABLE posts ADD COLUMN spoiler INTEGER DEFAULT 0")
    acols = {r["name"] for r in con.execute("PRAGMA table_info(accounts)")}
    for name, ddl in (("post_windows", "TEXT"), ("topic_tag", "TEXT"), ("first_comment", "TEXT"),
                      ("paused_until", "TEXT"), ("blur_auto", "INTEGER")):
        if name not in acols:
            con.execute(f"ALTER TABLE accounts ADD COLUMN {name} {ddl}")
    con.commit()
    return con


def _with_defaults(acc):
    for k, v in ACCOUNT_EXTRA.items():
        if acc.get(k) is None:
            acc[k] = v
    return acc


def parse_windows(text):
    """'11:00-14:00,19:30-01:00' -> [(660, 840), (1170, 60)] tính bằng phút trong ngày. Chuỗi rỗng = cả ngày."""
    out = []
    for part in (text or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*-\s*(\d{1,2})(?::(\d{2}))?", part)
        if not m:
            raise PostError(f"Giờ đăng không đúng dạng: '{part}'. Ví dụ đúng: 11:00-14:00,19:30-01:00")
        h1, m1, h2, m2 = int(m[1]), int(m[2] or 0), int(m[3]), int(m[4] or 0)
        if h1 > 24 or h2 > 24 or m1 > 59 or m2 > 59:
            raise PostError(f"Giờ đăng không hợp lệ: '{part}'.")
        out.append(((h1 * 60 + m1) % 1440, (h2 * 60 + m2) % 1440))
    return out


def in_post_window(acc, when=None):
    """Đang ở trong giờ vàng của tài khoản không. Khung qua nửa đêm (19:30-01:00) được hỗ trợ."""
    wins = parse_windows(_with_defaults(dict(acc))["post_windows"])
    if not wins:
        return True
    when = when or dt.datetime.now()
    m = when.hour * 60 + when.minute
    for a, b in wins:
        if a == b or (a < b and a <= m < b) or (a > b and (m >= a or m < b)):
            return True
    return False


def is_paused(acc, when=None):
    """Tài khoản đang tạm nghỉ (tới hết ngày paused_until)."""
    until = (_with_defaults(dict(acc))["paused_until"] or "").strip()
    if not until:
        return False
    today = (when or dt.datetime.now()).date().isoformat()
    return today <= until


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
    rows = [_with_defaults(dict(r)) for r in db().execute("SELECT * FROM accounts ORDER BY id")]
    if not include_token:
        for r in rows:
            r.pop("token", None)
    return rows


def get_account(aid):
    ensure_default_account()
    r = db().execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
    if not r:
        raise PostError("Không tìm thấy tài khoản này. Thêm tài khoản ở tab Tài khoản.")
    return _with_defaults(dict(r))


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
    if "post_windows" in values:
        wins = (values["post_windows"] or "").strip()
        parse_windows(wins)   # báo lỗi nếu sai dạng
        con.execute("UPDATE accounts SET post_windows=? WHERE id=?", (wins, aid))
    if "topic_tag" in values:
        tag = (values["topic_tag"] or "").strip().lstrip("#").replace(".", "").replace("&", "")[:50]
        con.execute("UPDATE accounts SET topic_tag=? WHERE id=?", (tag, aid))
    if "first_comment" in values:
        fc = (values["first_comment"] or "").strip()
        if len(fc) > MAX_CHARS:
            raise PostError(f"Bình luận đầu dài {len(fc)} ký tự, Threads giới hạn {MAX_CHARS}.")
        con.execute("UPDATE accounts SET first_comment=? WHERE id=?", (fc, aid))
    if "paused_until" in values:
        until = (values["paused_until"] or "").strip()
        if until:
            try:
                dt.date.fromisoformat(until)
            except ValueError:
                raise PostError("Ngày nghỉ phải có dạng năm-tháng-ngày, ví dụ 2026-12-11.")
        con.execute("UPDATE accounts SET paused_until=? WHERE id=?", (until, aid))
    if "blur_auto" in values:
        con.execute("UPDATE accounts SET blur_auto=? WHERE id=?", (1 if values["blur_auto"] else 0, aid))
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
        body = rewrite_bait(body.split("\n---")[0].strip(), seed=title)
        if body and not problems(body):
            caps.append({"title": title.strip(), "text": body})
    return caps


def normalize_text(text):
    """Đổi chữ viết tắt sang chữ đầy đủ (cmt -> bình luận, lun -> luôn...)."""
    def rep(m):
        full = ABBREVIATIONS[m.group(1).lower()]
        return full[0].upper() + full[1:] if m.group(1)[0].isupper() else full
    return ABBREV_RE.sub(rep, text)


def rewrite_bait(text, seed=""):
    """Thay dòng kêu gọi kiểu "bình luận MẪU" bằng một câu hỏi tự nhiên, rồi bỏ viết tắt.
    seed giữ cho cùng một bài luôn ra cùng một câu (để nhận biết bài đã dùng)."""
    import zlib
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if BAIT_RE.search(line):
            lines[i] = QUESTION_CTAS[zlib.crc32((seed or line).encode("utf-8")) % len(QUESTION_CTAS)]
    return normalize_text("\n".join(lines))


def split_parts(value):
    """Chuỗi bài lưu dạng JSON trong cột thread_parts."""
    if not value:
        return []
    try:
        return [p for p in json.loads(value) if (p or "").strip()]
    except (ValueError, TypeError):
        return []


def problems(text: str, has_images: bool = False):
    """Lỗi chặn đăng. Số tiền cụ thể chỉ được phép khi bài có gắn ảnh (ảnh chụp thu nhập thật làm bằng chứng)."""
    errs = []
    if BAIT_RE.search(text):
        errs.append('có câu kêu gọi kiểu "bình luận MẪU" (Threads dễ bóp), hãy dùng câu hỏi tự nhiên')
    abbr = sorted({m.lower() for m in ABBREV_RE.findall(text)})
    if abbr:
        errs.append("có chữ viết tắt (" + ", ".join(abbr) + "), nên viết đầy đủ")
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
    rows = db().execute("SELECT text FROM posts").fetchall()
    used = {r["text"] for r in rows}
    used_first = {_first_line(r["text"]) for r in rows}   # bài cũ có câu kêu gọi khác vẫn nhận ra nhờ dòng đầu
    fresh = [c for c in load_bank() if c["text"] not in used and _first_line(c["text"]) not in used_first]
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


UPLOAD_REUSE_HOURS = 22      # link ImgBB tự xoá sau 24 giờ -> dùng lại trong 22 giờ cho an toàn
IMGBB_PAUSE_HOURS = 2        # ImgBB báo vượt giới hạn thì ngừng tải ảnh 2 giờ, tránh bị khoá lâu hơn


def _setting(key, value=None):
    con = db()
    if value is None:
        r = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None
    con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
    con.commit()


def _cached_upload(path):
    """Link đã tải lên gần đây của đúng ảnh này (cùng tên, cùng thời điểm sửa file), còn hạn dùng lại."""
    con = db()
    con.execute("""CREATE TABLE IF NOT EXISTS upload_cache (
        name TEXT PRIMARY KEY, mtime REAL, url TEXT, uploaded_at TEXT)""")
    r = con.execute("SELECT mtime, url, uploaded_at FROM upload_cache WHERE name=?", (path.name,)).fetchone()
    if not r or abs((r["mtime"] or 0) - path.stat().st_mtime) > 1:
        return None
    if dt.datetime.now() - dt.datetime.fromisoformat(r["uploaded_at"]) > dt.timedelta(hours=UPLOAD_REUSE_HOURS):
        return None
    return r["url"]


def _save_upload(path, url):
    con = db()
    con.execute("INSERT OR REPLACE INTO upload_cache (name, mtime, url, uploaded_at) VALUES (?,?,?,?)",
                (path.name, path.stat().st_mtime, url, now()))
    con.commit()


def _upload_litterbox(path: pathlib.Path) -> str:
    """Dự phòng: đưa ảnh lên Litterbox (lưu 24 giờ). Dịch vụ này hay chặn nên có thể lỗi."""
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
                _save_upload(path, url)
                return url
            last = url[:200]
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(3 * (attempt + 1))
    raise PostError(f"Không tải được ảnh {path.name} lên Litterbox để lấy link: {last}")


def upload_temp(path: pathlib.Path) -> str:
    """Đưa ảnh lên chỗ trung gian để Threads có link công khai mà tải về.
    Có key ImgBB thì thử ImgBB trước. Nếu ImgBB đang tạm chặn hoặc vừa báo giới hạn
    thì chuyển sang Litterbox (dự phòng) thay vì bỏ ảnh. Chưa có key thì dùng Litterbox luôn.
    Mỗi ảnh chỉ tải lên một lần rồi dùng lại link trong 22 giờ."""
    cached = _cached_upload(path)
    if cached:
        return cached
    key = read_imgbb_key()
    if key:
        until = _setting("imgbb_paused_until")
        paused = bool(until) and dt.datetime.now() < dt.datetime.fromisoformat(until)
        if not paused:
            try:
                url = upload_imgbb(prepare_image(path), key, path.stem[:60])
                _save_upload(path, url)
                return url
            except PostError as e:
                if "rate limit" not in str(e).lower():
                    raise
                until = (dt.datetime.now() + dt.timedelta(hours=IMGBB_PAUSE_HOURS)).isoformat(timespec="seconds")
                _setting("imgbb_paused_until", until)
        # ImgBB đang chặn: chuyển sang Litterbox
    return _upload_litterbox(path)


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
    for i, part in enumerate(split_parts(p["thread_parts"]), 1):
        errs += [f"phần {i}: {e}" for e in problems(part, False)]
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

    # Thẻ chủ đề (1 thẻ/bài) và làm mờ ảnh: tham số phụ, Threads không nhận thì đăng lại không kèm
    extras = {}
    if acc.get("topic_tag"):
        extras["topic_tag"] = acc["topic_tag"]
    spoiler = bool(p["spoiler"]) and bool(urls)
    try:
        if not urls:
            c = _create_container(user_id, {"media_type": "TEXT", "text": p["text"]}, extras, token)
        elif len(urls) == 1:
            c = _create_container(user_id, {"media_type": "IMAGE", "image_url": urls[0], "text": p["text"]},
                                  dict(extras, **({"is_spoiler_media": "true"} if spoiler else {})), token)
        else:
            children = []
            for u in urls:
                item = _call("POST", f"{user_id}/threads",
                             {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true"}, token)
                wait_ready(item["id"], token)
                children.append(item["id"])
            c = _create_container(user_id, {"media_type": "CAROUSEL", "children": ",".join(children),
                                            "text": p["text"]},
                                  dict(extras, **({"is_spoiler_media": "true"} if spoiler else {})), token)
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

    # Chuỗi bài: từng phần trả lời nối tiếp phần trước. Bình luận link đầu: trả lời bài chính,
    # hoặc nối vào cuối chuỗi nếu có chuỗi. Lỗi ở đây chỉ ghi cảnh báo, bài chính vẫn tính là đã đăng.
    last_id = res["id"]
    for i, part in enumerate(split_parts(p["thread_parts"]), 1):
        try:
            last_id = _reply(user_id, last_id, part, token)
        except PostError as e:
            print(f"Cảnh báo: không đăng được phần {i} của chuỗi bài {post_id}: {e}")
            break
    if acc.get("first_comment"):
        try:
            _reply(user_id, last_id, acc["first_comment"], token)
        except PostError as e:
            print(f"Cảnh báo: không đăng được bình luận link đầu cho bài {post_id} "
                  f"(cần quyền threads_manage_replies và token mới): {e}")
    return permalink


def _create_container(user_id, params, extras, token):
    """Tạo container kèm tham số phụ; Threads báo không nhận tham số phụ thì tạo lại không kèm."""
    if not extras:
        return _call("POST", f"{user_id}/threads", params, token)
    try:
        return _call("POST", f"{user_id}/threads", dict(params, **extras), token)
    except PostError as e:
        msg = str(e).lower()
        if "(400)" in msg and any(k in msg for k in ("param", "topic", "spoiler", "invalid", "unknown", "not")):
            print(f"Cảnh báo: Threads không nhận {', '.join(extras)} ({e}); đăng lại không kèm.")
            return _call("POST", f"{user_id}/threads", params, token)
        raise


def _reply(user_id, reply_to_id, text, token):
    """Đăng một trả lời (bình luận) dưới bài reply_to_id. Trả về id của trả lời vừa đăng."""
    errs = [e for e in problems(text, False) if "con số thu nhập" not in e]
    if errs:
        raise PostError("nội dung chưa đạt: " + "; ".join(errs))
    c = _call("POST", f"{user_id}/threads",
              {"media_type": "TEXT", "text": text, "reply_to_id": reply_to_id}, token)
    wait_ready(c["id"], token)
    return _call("POST", f"{user_id}/threads_publish", {"creation_id": c["id"]}, token)["id"]


def refresh_metrics(aid=None, since_days=None):
    """Lấy lượt xem, tim, trả lời... của các bài đã đăng. Cần quyền threads_manage_insights.
    since_days: chỉ cập nhật bài đăng trong vài ngày gần đây (lịch tự đăng dùng để đỡ tốn lượt gọi API)."""
    con = db()
    tokens = {a["id"]: a["token"] for a in list_accounts(include_token=True)}
    q = "SELECT id, thread_id, permalink, account_id FROM posts WHERE status='posted' AND thread_id != ''"
    args = []
    if aid:
        q += " AND account_id=?"
        args.append(aid)
    if since_days:
        q += " AND posted_at >= ?"
        args.append((dt.datetime.now() - dt.timedelta(days=since_days)).isoformat(timespec="seconds"))
    rows = con.execute(q, args).fetchall()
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


def style_of(angle):
    """Nhận ra công thức của một bài từ cột angle (bài cũ không có tên công thức thì là bài tuyển dài)."""
    import generator
    a = angle or ""
    for s in generator.STYLES:
        if s != "Bài tuyển dài" and s in a:
            return s
    return "Bài tuyển dài"


def style_weights(aid, days=14):
    """Trọng số chọn công thức cho bài tự động, học từ số liệu thật của chính tài khoản.
    Điểm = lượt xem TB + 20 x bình luận TB trong 14 ngày gần nhất. Công thức có dưới 5 bài dùng điểm mặc định
    để vẫn được thử; mỗi công thức giữ tối thiểu 4% tỉ lệ để không bao giờ bị bỏ hẳn."""
    import generator
    since = (dt.datetime.now() - dt.timedelta(days=days)).isoformat(timespec="seconds")
    rows = db().execute("SELECT angle, views, replies FROM posts WHERE account_id=? AND status='posted' "
                        "AND views IS NOT NULL AND posted_at >= ?", (aid, since)).fetchall()
    stats = {}
    for r in rows:
        stats.setdefault(style_of(r["angle"]), []).append((r["views"] or 0) + 20 * (r["replies"] or 0))
    known = [sum(v) / len(v) for v in stats.values() if len(v) >= 5]
    default = max(known) if known else 1.0   # công thức mới được thử ngang công thức tốt nhất
    scores = {}
    for s in generator.STYLES:
        v = stats.get(s, [])
        scores[s] = (sum(v) / len(v)) if len(v) >= 5 else default * generator.STYLE_PRIOR.get(s, 1.0)
    total = sum(scores.values()) or 1.0
    floor = 0.04
    weights = {s: floor + (1 - floor * len(scores)) * (sc / total) for s, sc in scores.items()}
    return weights


def make_auto_post(aid):
    """Tự tạo một bài mới kèm 1-2 ảnh ngẫu nhiên. Trả về (góc bài, caption, ảnh, các phần chuỗi bài).
    Không trùng bài nào đã có ở mọi tài khoản, không lặp câu mở đầu của các bài gần nhất trên mọi tài khoản.
    Công thức được chọn theo trọng số học từ số liệu (style_weights)."""
    import generator
    con = db()
    rows = con.execute("SELECT text, angle, account_id FROM posts ORDER BY id DESC").fetchall()
    n_acc = max(1, con.execute("SELECT COUNT(*) FROM accounts WHERE enabled=1").fetchone()[0])
    used_texts = {r["text"].strip() for r in rows}
    used_first = {_first_line(r["text"]) for r in rows}
    recent_openers = {_first_line(r["text"]) for r in rows[:3 + n_acc]}
    weights = style_weights(aid)
    style = random.choices(list(weights), weights=list(weights.values()))[0]

    if style == "Bài tuyển dài":
        c = bank_pick()
        if c:
            return f"Tự động – {c['title']}", c["text"], random_images(), []
    for _ in range(80):
        r = generator.generate(style=style)
        if not r:
            continue
        angle, text, parts = r
        first = _first_line(text)
        if text.strip() in used_texts or first in recent_openers:
            continue
        if style == "Chuỗi hướng dẫn" and first in used_first and random.random() < 0.7:
            continue   # chuỗi bài có ít câu mở đầu, hạn chế lặp lại
        return f"Tự động – {angle}", text, random_images(), parts
    raise PostError("Không ghép được caption mới không trùng bài cũ. Nhắn Claude bổ sung kho câu hoặc viết thêm bài.")


def auto_post(aid):
    """Dùng cho lịch tự đăng khi hàng chờ của tài khoản trống và tài khoản đang bật Tự động đăng."""
    check_limits(aid)          # kiểm tra trước để không tạo bài thừa khi đang chạm giới hạn
    angle, text, images, parts = make_auto_post(aid)
    acc = get_account(aid)
    # Mẹo viral: ảnh mờ khiến người lướt dừng lại -> làm mờ ảnh ở bài khoe kết quả nếu tài khoản bật
    spoiler = 1 if (acc.get("blur_auto") and images and style_of(angle) in ("Khoe ngắn", "Tổng kết tuần")) else 0
    con = db()
    ts = now()
    cur = con.execute("INSERT INTO posts (text, angle, image, status, created_at, approved_at, account_id, "
                      "thread_parts, spoiler) VALUES (?,?,?,?,?,?,?,?,?)",
                      (text, angle, "|".join(images), "approved", ts, ts, aid,
                       json.dumps(parts, ensure_ascii=False) if parts else "", spoiler))
    con.commit()
    return cur.lastrowid, publish_post(cur.lastrowid)
