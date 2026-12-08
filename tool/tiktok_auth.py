#!/usr/bin/env python3
"""Tạo tiktok_token.json để đưa video vào hộp thư (nháp) TikTok.

Chuẩn bị:
1. Tạo app tại https://developers.tiktok.com, thêm sản phẩm Content Posting API,
   bật scope video.upload (Upload, không phải Direct Post).
2. Thêm redirect URI trong app, ví dụ http://127.0.0.1:8766/callback
3. Đặt tiktok_client_key.txt và tiktok_client_secret.txt trong thư mục dữ liệu.
4. Chạy: python tiktok_auth.py
   Nếu redirect URI không phải localhost, chạy: python tiktok_auth.py --manual
"""
import argparse
import http.server
import json
import os
import pathlib
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

import core

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
SCOPE = os.environ.get("TIKTOK_SCOPE", "user.info.basic,video.upload")


def read_first(name):
    path = core.DATA_DIR / name
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def exchange(code, key, secret, redirect_uri):
    body = urllib.parse.urlencode({
        "client_key": key,
        "client_secret": secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Đổi code thất bại ({e.code}): {e.read().decode('utf-8', 'replace')}")
    if not res.get("access_token"):
        raise SystemExit("TikTok không trả access_token: " + json.dumps(res, ensure_ascii=False))
    return res


def parse_code(raw):
    raw = raw.strip()
    if raw.startswith("http"):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(raw).query)
        if "error" in q:
            raise SystemExit("TikTok báo lỗi: " + q.get("error_description", q["error"])[0])
        return (q.get("code") or [""])[0]
    return raw


def main():
    ap = argparse.ArgumentParser(description="Tạo token TikTok cho Threads Studio")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--redirect-uri", default=os.environ.get("TIKTOK_REDIRECT_URI", ""))
    ap.add_argument("--manual", action="store_true", help="Dán URL callback thủ công")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    key = os.environ.get("TIKTOK_CLIENT_KEY") or read_first("tiktok_client_key.txt")
    secret = os.environ.get("TIKTOK_CLIENT_SECRET") or read_first("tiktok_client_secret.txt")
    if not key or not secret:
        raise SystemExit("Thiếu tiktok_client_key.txt / tiktok_client_secret.txt trong thư mục dữ liệu.")

    redirect_uri = args.redirect_uri or f"http://127.0.0.1:{args.port}/callback"
    state = secrets.token_urlsafe(16)
    auth = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_key": key,
        "scope": SCOPE,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "state": state,
    })

    code = ""
    if args.manual:
        print("Mở URL này để cấp quyền TikTok:")
        print(auth)
        if not args.no_browser:
            webbrowser.open(auth)
        code = parse_code(input("Dán URL callback (hoặc mã code): "))
    else:
        parsed = urllib.parse.urlsplit(redirect_uri)
        if parsed.hostname not in ("127.0.0.1", "localhost"):
            raise SystemExit("Redirect URI không phải localhost. Đăng ký URI đó trong app TikTok "
                             "rồi chạy lại với --manual.")
        result = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                if "code" in q:
                    result["code"] = q["code"][0]
                elif "error" in q:
                    result["error"] = q.get("error_description", q["error"])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                msg = "Đã nhận mã. Quay lại cửa sổ terminal." if "code" in result else "Có lỗi, xem terminal."
                self.wfile.write(f"<html><body style='font-family:sans-serif'><h2>{msg}</h2></body></html>".encode())
                threading.Thread(target=self.server.shutdown, daemon=True).start()

            def log_message(self, *a):
                pass

        server = http.server.HTTPServer((parsed.hostname, args.port), Handler)
        print("Mở URL này để cấp quyền TikTok:")
        print(auth)
        if not args.no_browser:
            webbrowser.open(auth)
        print(f"Đang chờ callback tại {redirect_uri} ...")
        server.serve_forever()
        if result.get("error"):
            raise SystemExit("TikTok báo lỗi: " + result["error"])
        code = result.get("code", "")
    if not code:
        raise SystemExit("Không nhận được code từ TikTok.")

    token = exchange(code, key, secret, redirect_uri)
    out = {
        "access_token": token["access_token"],
        "refresh_token": token.get("refresh_token", ""),
        "open_id": token.get("open_id", ""),
        "scope": token.get("scope", SCOPE),
        "token_type": token.get("token_type", "Bearer"),
        "expires_at": time.time() + int(token.get("expires_in", 86400)),
    }
    path = core.DATA_DIR / "tiktok_token.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã lưu {path}")


if __name__ == "__main__":
    main()
