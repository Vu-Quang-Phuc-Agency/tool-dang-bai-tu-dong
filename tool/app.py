"""Web app quản lý bài Threads tuyển creator CapCut. Chạy: python app.py (hoặc bấm đúp Mo_Tool.bat)."""
import json
import os
import pathlib
import re
import socket
import sys
import threading
import webbrowser

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

import core
import generator
import platforms

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", 5050))
URL = f"http://{HOST}:{PORT}"
STATIC = pathlib.Path(__file__).resolve().parent / "static"
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_UPLOAD_MB", "4096")) * 1024 * 1024


def fail(msg, code=400):
    return jsonify(error=msg), code


def clean_images(names):
    """Chỉ nhận tên ảnh có trong kho, bỏ trùng, tối đa MAX_IMAGES."""
    if isinstance(names, str):
        names = core.split_images(names)
    out = []
    for n in core.existing_images(names or []):
        if n not in out:
            out.append(n)
    return out[:core.MAX_IMAGES]


def clean_video(name):
    name = secure_filename(name or "")
    return name if name and (core.VIDEO_DIR / name).is_file() else ""


def post_dict(r, results=None):
    d = dict(r)
    d["images"] = core.existing_images(core.split_images(d.pop("image", "")))
    d["targets"] = core.split_targets(d.get("targets")) or ["threads"]
    d["video"] = d.get("video") or ""
    d["results"] = results or []
    d["parts"] = core.split_parts(d.pop("thread_parts", ""))
    d["spoiler"] = bool(d.get("spoiler"))
    return d


def clean_parts(parts):
    """Các phần của chuỗi bài: bỏ phần trống, tối đa 10 phần."""
    if isinstance(parts, str):
        parts = parts.split(core.THREAD_SEP)
    return [p.strip() for p in (parts or []) if (p or "").strip()][:10]


def parts_problems(parts):
    return [f"phần {i}: {e}" for i, p in enumerate(parts, 1) for e in core.problems(p, False)]


def parts_json(parts):
    return json.dumps(parts, ensure_ascii=False) if parts else ""


def split_compose(text):
    """Ô soạn bài: phần trước dòng '---' đầu tiên là bài chính, các phần sau là chuỗi bài trả lời nối tiếp."""
    chunks = [c.strip() for c in re.split(r"\n\s*---\s*\n", "\n" + (text or "").strip() + "\n")]
    chunks = [c for c in chunks if c]
    return (chunks[0] if chunks else ""), clean_parts(chunks[1:])


def account_id_from(value):
    """Tài khoản được chọn; không chọn thì lấy tài khoản chính."""
    if value in (None, "", "all"):
        return core.default_account_id()
    try:
        aid = int(value)
    except (TypeError, ValueError):
        raise core.PostError("Tài khoản không hợp lệ.")
    core.get_account(aid)   # báo lỗi nếu không tồn tại
    return aid


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/anh/<path:name>")
def image_file(name):
    return send_from_directory(core.IMAGE_DIR, name)


@app.get("/video/<path:name>")
def video_file(name):
    return send_from_directory(core.VIDEO_DIR, name)


@app.get("/api/state")
def state():
    core.sync_images()
    con = core.db()
    results = {}
    for r in con.execute("SELECT * FROM post_targets ORDER BY platform"):
        results.setdefault(r["post_id"], []).append(dict(r))
    posts = [post_dict(r, results.get(r["id"], []))
             for r in con.execute("SELECT * FROM posts ORDER BY id DESC")]
    images = [dict(r) for r in con.execute("SELECT name, added_at FROM images ORDER BY added_at DESC")
              if (core.IMAGE_DIR / r["name"]).is_file()]
    used = {p["text"] for p in posts}
    used_first = {core._first_line(p["text"]) for p in posts}
    bank_left = sum(1 for c in core.load_bank()
                    if c["text"] not in used and core._first_line(c["text"]) not in used_first)
    accounts = core.list_accounts()
    for a in accounts:
        a["posted"] = con.execute("SELECT COUNT(*) FROM posts WHERE account_id=? AND status='posted'",
                                  (a["id"],)).fetchone()[0]
    return jsonify(posts=posts, images=images, videos=core.list_videos(),
                   platforms=platforms.platform_status(), data_dir=str(core.DATA_DIR),
                   bank_left=bank_left, angles=list(generator.ANGLES), styles=generator.STYLES,
                   accounts=accounts, max_images=core.MAX_IMAGES)


@app.get("/api/accounts")
def accounts_list():
    return jsonify(accounts=core.list_accounts())


@app.post("/api/accounts")
def accounts_add():
    d = request.json or {}
    try:
        aid = core.add_account(d.get("label", ""), d.get("token", ""))
    except core.PostError as e:
        return fail(str(e))
    return jsonify(id=aid)


@app.put("/api/accounts/<int:aid>")
def accounts_update(aid):
    try:
        core.update_account(aid, request.json or {})
    except core.PostError as e:
        return fail(str(e))
    except (ValueError, TypeError):
        return fail("Giá trị phải là số nguyên.")
    return jsonify(ok=True)


@app.delete("/api/accounts/<int:aid>")
def accounts_delete(aid):
    con = core.db()
    if con.execute("SELECT 1 FROM posts WHERE account_id=? AND status='posted'", (aid,)).fetchone():
        return fail("Tài khoản này đã có bài đăng qua tool, không xoá được để giữ lịch sử. Hãy tắt tài khoản thay vì xoá.")
    try:
        core.delete_account(aid)
    except core.PostError as e:
        return fail(str(e))
    return jsonify(ok=True)


@app.post("/api/generate")
def gen():
    d = request.json or {}
    r = generator.generate(d.get("angle") or None, style=d.get("style") or None)
    if not r:
        return fail("Không ghép được caption đạt yêu cầu, thử lại nhé.")
    return jsonify(angle=r[0], text=r[1], parts=r[2], images=core.random_images())


@app.post("/api/bank")
def bank():
    c = core.bank_pick()
    if not c:
        return fail("Kho caption viết sẵn đã dùng hết. Nhắn Claude viết thêm đợt mới.")
    return jsonify(angle=c["title"], text=c["text"], images=core.random_images())


@app.post("/api/random-images")
def rand_images():
    return jsonify(images=core.random_images())


@app.post("/api/check")
def check():
    d = request.json or {}
    targets = core.clean_targets(d.get("targets"))
    main, parts = split_compose(d.get("text", ""))
    problems = core.problems(main, bool(d.get("images"))) + parts_problems(parts)
    problems += core.target_problems(targets, d.get("video") or "")
    return jsonify(problems=problems, parts=len(parts))


@app.get("/api/settings")
def get_settings():
    try:
        return jsonify(core.get_settings(account_id_from(request.args.get("account_id"))))
    except core.PostError as e:
        return fail(str(e))


@app.put("/api/settings")
def put_settings():
    d = request.json or {}
    try:
        aid = account_id_from(d.get("account_id"))
        return jsonify(core.save_settings(aid, d))
    except core.PostError as e:
        return fail(str(e))
    except (ValueError, TypeError):
        return fail("Giá trị phải là số nguyên.")


@app.post("/api/posts")
def create_post():
    d = request.json or {}
    text, parts = split_compose(d.get("text") or "")
    if d.get("parts"):
        parts = clean_parts(d["parts"])
    status = d.get("status", "draft")
    if status not in ("draft", "approved"):
        return fail("Trạng thái không hợp lệ.")
    images = clean_images(d.get("images"))
    targets = core.clean_targets(d.get("targets"))
    video = clean_video(d.get("video"))
    errs = core.problems(text, bool(images)) + parts_problems(parts) + core.target_problems(targets, video)
    if status == "approved" and errs:
        return fail("Bài chưa đạt: " + "; ".join(errs))
    try:
        aid = account_id_from(d.get("account_id"))
    except core.PostError as e:
        return fail(str(e))
    con = core.db()
    ts = core.now()
    cur = con.execute("INSERT INTO posts (text, angle, image, video, targets, status, created_at, approved_at, "
                      "account_id, thread_parts, spoiler) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (text, d.get("angle", ""), "|".join(images), video, "|".join(targets), status, ts,
                       ts if status == "approved" else None, aid, parts_json(parts), 1 if d.get("spoiler") else 0))
    con.commit()
    return jsonify(id=cur.lastrowid)


@app.put("/api/posts/<int:pid>")
def update_post(pid):
    d = request.json or {}
    con = core.db()
    p = con.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
    if not p:
        return fail("Không tìm thấy bài.", 404)
    if p["status"] == "posted":
        return fail("Bài đã đăng thì không sửa được nữa.")
    if "text" in d:
        text, parts = split_compose(d["text"])
    else:
        text, parts = p["text"], core.split_parts(p["thread_parts"])
    images = clean_images(d["images"]) if "images" in d else clean_images(p["image"])
    targets = core.clean_targets(d["targets"]) if "targets" in d else core.clean_targets(p["targets"])
    video = clean_video(d["video"]) if "video" in d else (p["video"] or "")
    spoiler = (1 if d["spoiler"] else 0) if "spoiler" in d else (p["spoiler"] or 0)
    status = d.get("status", p["status"])
    if status == "failed":
        status = "draft"
    errs = core.problems(text, bool(images)) + parts_problems(parts) + core.target_problems(targets, video)
    if status == "approved" and errs:
        return fail("Bài chưa đạt: " + "; ".join(errs))
    approved_at = p["approved_at"]
    if status == "approved" and p["status"] != "approved":
        approved_at = core.now()
    con.execute("UPDATE posts SET text=?, image=?, video=?, targets=?, status=?, approved_at=?, error='', "
                "thread_parts=?, spoiler=? WHERE id=?",
                (text, "|".join(images), video, "|".join(targets), status, approved_at,
                 parts_json(parts), spoiler, pid))
    con.commit()
    return jsonify(ok=True)


@app.delete("/api/posts/<int:pid>")
def delete_post(pid):
    con = core.db()
    cur = con.execute("DELETE FROM posts WHERE id=? AND status != 'posted'", (pid,))
    if cur.rowcount:
        con.execute("DELETE FROM post_targets WHERE post_id=?", (pid,))
    con.commit()
    return jsonify(ok=True)


@app.post("/api/posts/<int:pid>/publish")
def publish(pid):
    try:
        results = core.publish_platforms(pid)
    except core.PostError as e:
        return fail(str(e))
    permalink = next((r.get("permalink") for r in results.values() if r.get("permalink")), "")
    errors = [f"{k}: {v.get('error', '')}" for k, v in results.items() if not v.get("ok")]
    if errors and not any(r.get("ok") for r in results.values()):
        return fail("; ".join(errors))
    return jsonify(results=results, permalink=permalink, errors=errors)


@app.get("/api/platforms")
def platform_info():
    return jsonify(platforms=platforms.platform_status(), data_dir=str(core.DATA_DIR))


@app.post("/api/metrics")
def metrics():
    d = request.json or {}
    try:
        aid = None if d.get("account_id") in (None, "", "all") else account_id_from(d.get("account_id"))
        n = core.refresh_metrics(aid)
    except core.PostError as e:
        return fail(str(e))
    return jsonify(updated=n)


@app.post("/api/images")
def upload_images():
    con = core.db()
    saved, skipped = [], []
    for f in request.files.getlist("files"):
        raw = f.filename or ""
        ext = pathlib.Path(raw).suffix.lower()
        if ext not in IMG_EXT:
            skipped.append(raw)
            continue
        stem = secure_filename(pathlib.Path(raw).stem)[:40] or "anh"
        name, i = f"{stem}{ext}", 1
        while (core.IMAGE_DIR / name).exists():
            name = f"{stem}_{i}{ext}"
            i += 1
        f.save(core.IMAGE_DIR / name)
        con.execute("INSERT OR REPLACE INTO images (name, public_url, added_at) VALUES (?,?,?)",
                    (name, "", core.now()))
        saved.append(name)
    con.commit()
    if not saved:
        return fail("Không có ảnh hợp lệ (nhận jpg, png, webp, gif, bmp).")
    return jsonify(saved=saved, skipped=skipped)


@app.delete("/api/images/<name>")
def delete_image(name):
    con = core.db()
    for r in con.execute("SELECT image FROM posts WHERE status IN ('draft','approved','failed')"):
        if name in core.split_images(r["image"]):
            return fail("Ảnh đang được gắn vào bài chưa đăng. Bỏ ảnh khỏi bài đó trước rồi xoá.")
    con.execute("DELETE FROM images WHERE name=?", (name,))
    con.commit()
    path = core.IMAGE_DIR / secure_filename(name)
    if path.is_file():
        path.unlink()
    return jsonify(ok=True)


@app.post("/api/videos")
def upload_videos():
    saved, skipped = [], []
    for f in request.files.getlist("files"):
        raw = f.filename or ""
        ext = pathlib.Path(raw).suffix.lower()
        if ext not in core.VIDEO_EXT:
            skipped.append(raw)
            continue
        stem = secure_filename(pathlib.Path(raw).stem)[:60] or "video"
        name, i = f"{stem}{ext}", 1
        while (core.VIDEO_DIR / name).exists():
            name = f"{stem}_{i}{ext}"
            i += 1
        f.save(core.VIDEO_DIR / name)
        saved.append(name)
    if not saved:
        return fail("Không có video hợp lệ (nhận mp4, mov, webm, m4v).")
    return jsonify(saved=saved, skipped=skipped)


@app.delete("/api/videos/<name>")
def delete_video(name):
    name = secure_filename(name)
    path = core.VIDEO_DIR / name
    if not name or not path.is_file():
        return fail("Không tìm thấy video.", 404)
    con = core.db()
    for r in con.execute("SELECT video FROM posts WHERE status IN ('draft','approved','failed')"):
        if r["video"] == name:
            return fail("Video đang gắn vào bài chưa đăng. Bỏ video khỏi bài đó trước rồi xoá.")
    path.unlink()
    return jsonify(ok=True)


def already_running():
    with socket.socket() as s:
        return s.connect_ex((HOST, PORT)) == 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if already_running():
        webbrowser.open(URL)
        sys.exit(0)
    core.db()
    core.migrate_old_log()
    if "--no-browser" not in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(URL)).start()
    print(f"Tool đang chạy tại {URL}. Giữ cửa sổ này mở trong lúc dùng tool, đóng lại là tắt tool.")
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
