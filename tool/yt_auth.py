#!/usr/bin/env python3
"""Tạo youtube_token.json để đăng video lên YouTube.

Chuẩn bị:
1. Tạo project trên Google Cloud, bật YouTube Data API v3.
2. Tạo OAuth client loại "Desktop app", tải JSON về đặt tên
   youtube_client_secret.json trong thư mục dữ liệu.
3. Chạy: python yt_auth.py

Cần quyền youtube.upload. Token có refresh_token để tool tự làm mới.
"""
import argparse
import http.server
import json
import pathlib
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

import core

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def load_client(path):
    if not path.is_file():
        raise SystemExit(f"Không thấy {path}. Tải OAuth client JSON của Google về đó trước.")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise SystemExit(f"{path} không phải JSON hợp lệ: {e}")
    block = data.get("installed") or data.get("web")
    if not block:
        raise SystemExit(f"{path} thiếu khối 'installed' hoặc 'web'.")
    return block


def exchange(code, client, redirect_uri):
    body = urllib.parse.urlencode({
        "code": code,
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Đổi code thất bại ({e.code}): {e.read().decode('utf-8', 'replace')}")


def main():
    ap = argparse.ArgumentParser(description="Tạo token YouTube cho Threads Studio")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--client-secret", default=str(core.DATA_DIR / "youtube_client_secret.json"))
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    client = load_client(pathlib.Path(args.client_secret))
    redirect_uri = f"http://127.0.0.1:{args.port}/oauth2callback"
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if "code" in query:
                result["code"] = query["code"][0]
            elif "error" in query:
                result["error"] = query.get("error_description", query["error"])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Đã nhận mã. Quay lại cửa sổ terminal." if "code" in result else "Có lỗi, xem terminal."
            self.wfile.write(f"<html><body style='font-family:sans-serif'><h2>{msg}</h2></body></html>".encode())
            threading.Thread(target=self.server.shutdown, daemon=True).start()

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", args.port), Handler)
    auth = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })
    print("Mở URL này để cấp quyền YouTube upload:")
    print(auth)
    if not args.no_browser:
        webbrowser.open(auth)
    print(f"Đang chờ callback tại {redirect_uri} ...")
    server.serve_forever()

    if result.get("error"):
        raise SystemExit("Google báo lỗi: " + result["error"])
    if not result.get("code"):
        raise SystemExit("Không nhận được code từ Google.")
    token = exchange(result["code"], client, redirect_uri)
    out = {
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "refresh_token": token.get("refresh_token", ""),
        "access_token": token.get("access_token", ""),
        "expires_at": time.time() + int(token.get("expires_in", 3600)),
        "scope": token.get("scope", SCOPE),
        "token_type": token.get("token_type", "Bearer"),
    }
    if not out["refresh_token"]:
        print("Cảnh báo: Google không trả refresh_token. Xoá quyền app cũ rồi chạy lại.")
    path = core.DATA_DIR / "youtube_token.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã lưu {path}")


if __name__ == "__main__":
    main()
