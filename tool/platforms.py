"""Đăng bài lên Facebook Page, YouTube và TikTok.

Chỉ dùng thư viện chuẩn. Thông tin xác thực nằm trong thư mục dữ liệu (THREADS_STUDIO_DATA_DIR):

- Facebook: fb_page_id.txt, fb_token.txt
- YouTube:  youtube_client_secret.json, youtube_token.json
- TikTok:   tiktok_client_key.txt, tiktok_client_secret.txt, tiktok_token.json

File token được tạo bởi yt_auth.py / tiktok_auth.py. Có thể đặt biến môi trường
FB_PAGE_ID, FB_TOKEN, TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET để khỏi dùng file.
"""
import http.client
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

import core

FB_VERSION = os.environ.get("FB_GRAPH_VERSION", "v27.0")
GRAPH = "https://graph.facebook.com"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_TOKEN = "https://oauth2.googleapis.com/token"
TT_API = "https://open.tiktokapis.com"
TT_TOKEN = TT_API + "/v2/oauth/token/"
TT_INIT_INBOX = TT_API + "/v2/post/publish/inbox/video/init/"
TT_STATUS = TT_API + "/v2/post/publish/status/fetch/"

CHUNK_YT = 8 * 1024 * 1024
CHUNK_TT = 10 * 1024 * 1024
TT_MAX_SINGLE = 64 * 1024 * 1024
USER_AGENT = "ThreadsStudio/1.1 (+qphucteam)"


def _read_text(name):
    path = core.DATA_DIR / name
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8-sig")


def _first_line(text):
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def _fb_page_id():
    return os.environ.get("FB_PAGE_ID") or _first_line(_read_text("fb_page_id.txt"))


def _fb_token():
    return os.environ.get("FB_TOKEN") or _first_line(_read_text("fb_token.txt"))


def _json_file(name):
    path = core.DATA_DIR / name
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        return None


def _tiktok_client():
    key = os.environ.get("TIKTOK_CLIENT_KEY") or _first_line(_read_text("tiktok_client_key.txt"))
    secret = os.environ.get("TIKTOK_CLIENT_SECRET") or _first_line(_read_text("tiktok_client_secret.txt"))
    return key, secret


def platform_status():
    page_id, fb_token = _fb_page_id(), _fb_token()
    yt_secret = _json_file("youtube_client_secret.json")
    yt_token = _json_file("youtube_token.json")
    tt_key, tt_secret = _tiktok_client()
    tt_token = _json_file("tiktok_token.json")
    return {
        "threads": {
            "configured": bool(core.read_token()),
            "label": "Threads",
            "files": ["token.txt"],
            "note": "Dùng chung token Threads hiện có.",
        },
        "facebook": {
            "configured": bool(page_id and fb_token),
            "label": "Facebook Page",
            "files": ["fb_page_id.txt", "fb_token.txt"],
            "note": "Cần Page ID và Page access token dài hạn. Ảnh được tải lên ImgBB/Litterbox để Facebook lấy về.",
        },
        "youtube": {
            "configured": bool(yt_secret and yt_token and (yt_token.get("refresh_token") or yt_token.get("access_token"))),
            "label": "YouTube",
            "files": ["youtube_client_secret.json", "youtube_token.json"],
            "note": "Chỉ đăng video. Tạo token bằng: python yt_auth.py",
        },
        "tiktok": {
            "configured": bool(tt_key and tt_secret and tt_token and tt_token.get("access_token")),
            "label": "TikTok",
            "files": ["tiktok_client_key.txt", "tiktok_client_secret.txt", "tiktok_token.json"],
            "note": "Đăng video dạng bản nháp vào hộp thư TikTok (video.upload), người dùng mở app TikTok để đăng. Tạo token bằng: python tiktok_auth.py",
        },
    }


def _request(method, url, data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    req.add_header("User-Agent", USER_AGENT)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except urllib.error.URLError as e:
        raise core.PostError(f"Không kết nối được {urllib.parse.urlsplit(url).netloc}: {e.reason}")


def _json(raw, provider):
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        raise core.PostError(f"{provider} trả về dữ liệu không phải JSON: {raw[:200]!r}")


def _error_message(res):
    err = res.get("error") or {}
    if isinstance(err, dict):
        return err.get("message") or json.dumps(err, ensure_ascii=False)[:300]
    return str(err)[:300]


# ---------------------------------------------------------------- Facebook

def _fb_call(method, path, params):
    page_id = _fb_page_id()
    token = _fb_token()
    if not page_id or not token:
        raise core.PostError("Chưa cấu hình Facebook: cần fb_page_id.txt và fb_token.txt.")
    params = dict(params, access_token=token)
    url = f"{GRAPH}/{FB_VERSION}/{path.lstrip('/')}"
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
        data = None
    else:
        data = urllib.parse.urlencode(params).encode()
    status, _, raw = _request(method, url, data,
                              {"Content-Type": "application/x-www-form-urlencoded"} if data else None)
    res = _json(raw, "Facebook")
    if status >= 400 or res.get("error"):
        raise core.PostError(f"Facebook báo lỗi ({status}): {_error_message(res)}")
    return res


def _publish_facebook(post):
    page_id = _fb_page_id()
    text = post["text"]
    images = core.existing_images(core.split_images(post["image"]))[:core.MAX_IMAGES]
    urls = []
    for name in images:
        try:
            urls.append(core.upload_temp(core.IMAGE_DIR / name))
        except core.PostError as e:
            print(f"Cảnh báo Facebook: bỏ ảnh {name} vì {e}")

    if not urls:
        res = _fb_call("POST", f"{page_id}/feed", {"message": text})
        post_id = res.get("id", "")
    elif len(urls) == 1:
        res = _fb_call("POST", f"{page_id}/photos", {"url": urls[0], "message": text})
        post_id = res.get("post_id") or res.get("id", "")
    else:
        media_ids = []
        for url in urls:
            r = _fb_call("POST", f"{page_id}/photos", {"url": url, "published": "false"})
            media_ids.append(r.get("id", ""))
        params = {"message": text}
        for i, media_id in enumerate(media_ids):
            params[f"attached_media[{i}]"] = json.dumps({"media_fbid": media_id})
        res = _fb_call("POST", f"{page_id}/feed", params)
        post_id = res.get("id", "")
    permalink = f"https://www.facebook.com/{post_id}" if post_id else ""
    return {"id": post_id, "permalink": permalink}


# ---------------------------------------------------------------- YouTube

def _youtube_token_data():
    data = _json_file("youtube_token.json")
    secret = _json_file("youtube_client_secret.json")
    if not data:
        raise core.PostError("Chưa có youtube_token.json. Chạy: python yt_auth.py")
    if secret:
        block = secret.get("installed") or secret.get("web") or {}
        data.setdefault("client_id", block.get("client_id", ""))
        data.setdefault("client_secret", block.get("client_secret", ""))
    if not data.get("client_id") or not data.get("client_secret"):
        raise core.PostError("youtube_token.json thiếu client_id/client_secret.")
    return data


def _youtube_access_token(data):
    expires = float(data.get("expires_at") or 0)
    if data.get("access_token") and expires > time.time() + 60:
        return data["access_token"]
    refresh = data.get("refresh_token")
    if not refresh:
        raise core.PostError("youtube_token.json thiếu refresh_token. Chạy lại: python yt_auth.py")
    body = urllib.parse.urlencode({
        "client_id": data["client_id"],
        "client_secret": data["client_secret"],
        "refresh_token": refresh,
        "grant_type": "refresh_token",
    }).encode()
    status, _, raw = _request("POST", YT_TOKEN, body, {"Content-Type": "application/x-www-form-urlencoded"})
    res = _json(raw, "YouTube")
    if status >= 400 or res.get("error"):
        raise core.PostError(f"Không làm mới được token YouTube: {res.get('error_description') or res.get('error')}")
    data["access_token"] = res["access_token"]
    data["expires_at"] = time.time() + int(res.get("expires_in", 3600))
    try:
        (core.DATA_DIR / "youtube_token.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
    return data["access_token"]


def _put_chunks(url, path, chunk_size, content_type, headers=None, ok=(200, 201), fixed_sizes=None):
    """PUT file theo từng đoạn, hỗ trợ 308 (resumable) và Content-Range."""
    total = path.stat().st_size
    parsed = urllib.parse.urlsplit(url)
    conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(parsed.netloc, timeout=300)
    target = parsed.path + (("?" + parsed.query) if parsed.query else "")
    start = 0
    index = 0
    with open(path, "rb") as f:
        while start < total:
            if fixed_sizes is not None:
                length = fixed_sizes[index]
            else:
                length = min(chunk_size, total - start)
            data = f.read(length)
            if not data:
                break
            end = start + len(data) - 1
            h = {"Content-Type": content_type, "Content-Length": str(len(data)),
                 "Content-Range": f"bytes {start}-{end}/{total}"}
            if headers:
                h.update(headers)
            try:
                conn.request("PUT", target, body=data, headers=h)
                resp = conn.getresponse()
                body = resp.read()
                status = resp.status
            except OSError as e:
                conn.close()
                raise core.PostError(f"Tải file lên thất bại: {e}")
            if status in ok or (status == 206 and end + 1 >= total):
                conn.close()
                return body
            if status in (206, 308):
                start = end + 1
                index += 1
                continue
            conn.close()
            text = body.decode("utf-8", "replace")[:300]
            raise core.PostError(f"Máy chủ từ chối file tải lên (HTTP {status}): {text}")
    conn.close()
    raise core.PostError("Tải file lên không hoàn tất.")


def _publish_youtube(post):
    data = _youtube_token_data()
    access = _youtube_access_token(data)
    video = post["video"]
    path = core.VIDEO_DIR / video if video else None
    if not path or not path.is_file():
        raise core.PostError("YouTube cần video: chọn video trong kho trước khi đăng.")
    text = post["text"]
    title = next((line.strip() for line in text.splitlines() if line.strip()), "Threads Studio")[:100]
    meta = {
        "snippet": {
            "title": title,
            "description": text[:5000],
            "categoryId": os.environ.get("YOUTUBE_CATEGORY_ID", "22"),
        },
        "status": {"privacyStatus": os.environ.get("YOUTUBE_PRIVACY", "public")},
    }
    size = path.stat().st_size
    status, headers, raw = _request(
        "POST",
        YT_UPLOAD + "?uploadType=resumable&part=snippet,status",
        json.dumps(meta, ensure_ascii=False).encode(),
        {"Authorization": "Bearer " + access,
         "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Length": str(size),
         "X-Upload-Content-Type": "video/*"},
    )
    if status not in (200, 201):
        res = _json(raw, "YouTube")
        raise core.PostError(f"YouTube từ chối khởi tạo upload ({status}): {_error_message(res)}")
    location = headers.get("Location") or headers.get("location")
    if not location:
        raise core.PostError("YouTube không trả về URL upload.")
    print(f"YouTube: đang tải {video} ({size / 1024 / 1024:.1f} MB) ...")
    body = _put_chunks(location, path, CHUNK_YT, "video/*")
    res = _json(body, "YouTube")
    video_id = res.get("id", "")
    if not video_id:
        raise core.PostError(f"YouTube không trả về video id: {json.dumps(res)[:300]}")
    return {"id": video_id, "permalink": f"https://youtu.be/{video_id}"}


# ---------------------------------------------------------------- TikTok

def _tiktok_token_data():
    data = _json_file("tiktok_token.json")
    if not data or not data.get("access_token"):
        raise core.PostError("Chưa có tiktok_token.json. Chạy: python tiktok_auth.py")
    return data


def _tiktok_access_token(data):
    expires = float(data.get("expires_at") or 0)
    if expires > time.time() + 60 or not data.get("refresh_token"):
        return data["access_token"]
    key, secret = _tiktok_client()
    if not key or not secret:
        return data["access_token"]
    body = urllib.parse.urlencode({
        "client_key": key, "client_secret": secret,
        "grant_type": "refresh_token", "refresh_token": data["refresh_token"],
    }).encode()
    status, _, raw = _request("POST", TT_TOKEN, body, {"Content-Type": "application/x-www-form-urlencoded"})
    res = _json(raw, "TikTok")
    if status >= 400 or not res.get("access_token"):
        raise core.PostError(f"Không làm mới được token TikTok: {res.get('error_description') or res.get('error')}")
    data.update({k: res.get(k) for k in ("access_token", "refresh_token", "expires_in", "scope", "token_type") if res.get(k)})
    data["expires_at"] = time.time() + int(res.get("expires_in", 86400))
    try:
        (core.DATA_DIR / "tiktok_token.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
    return data["access_token"]


def _tiktok_chunks(size):
    if size <= TT_MAX_SINGLE:
        return size, 1, [size]
    count = (size + CHUNK_TT - 1) // CHUNK_TT
    sizes = [CHUNK_TT] * (count - 1) + [size - CHUNK_TT * (count - 1)]
    return CHUNK_TT, count, sizes


def _publish_tiktok(post):
    data = _tiktok_token_data()
    access = _tiktok_access_token(data)
    video = post["video"]
    path = core.VIDEO_DIR / video if video else None
    if not path or not path.is_file():
        raise core.PostError("TikTok cần video: chọn video trong kho trước khi đăng.")
    size = path.stat().st_size
    chunk_size, count, sizes = _tiktok_chunks(size)
    init_body = {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": size,
            "chunk_size": chunk_size,
            "total_chunk_count": count,
        }
    }
    status, _, raw = _request("POST", TT_INIT_INBOX, json.dumps(init_body).encode(),
                              {"Authorization": "Bearer " + access,
                               "Content-Type": "application/json; charset=UTF-8"})
    res = _json(raw, "TikTok")
    if status >= 400 or (res.get("error") or {}).get("code") not in (None, "", "ok"):
        raise core.PostError(f"TikTok từ chối khởi tạo upload ({status}): {_error_message(res)}")
    info = res.get("data") or {}
    publish_id = info.get("publish_id", "")
    upload_url = info.get("upload_url", "")
    if not publish_id or not upload_url:
        raise core.PostError(f"TikTok không trả về publish_id/upload_url: {json.dumps(res)[:300]}")
    print(f"TikTok: đang tải {video} ({size / 1024 / 1024:.1f} MB) ...")
    _put_chunks(upload_url, path, chunk_size, "video/mp4",
                {"Content-Type": "video/mp4"}, (200, 201), sizes)

    for _ in range(40):
        time.sleep(3)
        st, _, raw = _request("POST", TT_STATUS, json.dumps({"publish_id": publish_id}).encode(),
                              {"Authorization": "Bearer " + access,
                               "Content-Type": "application/json; charset=UTF-8"})
        r = _json(raw, "TikTok")
        d = r.get("data") or {}
        state = d.get("status")
        if state in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return {"id": publish_id, "permalink": ""}
        if state == "FAILED":
            raise core.PostError(f"TikTok xử lý video thất bại: {d.get('fail_reason') or 'không rõ lý do'}")
    raise core.PostError("TikTok xử lý video quá lâu, kiểm tra hộp thư TikTok sau.")


# ---------------------------------------------------------------- điều phối

PUBLISHERS = {
    "facebook": _publish_facebook,
    "youtube": _publish_youtube,
    "tiktok": _publish_tiktok,
}


def publish(platform, post):
    fn = PUBLISHERS.get(platform)
    if not fn:
        raise core.PostError(f"Nền tảng không hỗ trợ: {platform}")
    return fn(post)
