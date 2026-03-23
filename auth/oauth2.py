"""freee OAuth2認証モジュール

OOB (urn:ietf:wg:oauth:2.0:oob) とローカルサーバー両対応。
"""

import json
import os
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN_FILE = Path(".token.json")
AUTHORIZE_URL = "https://accounts.secure.freee.co.jp/public_api/authorize"
TOKEN_URL = "https://accounts.secure.freee.co.jp/public_api/token"
OOB_URI = "urn:ietf:wg:oauth:2.0:oob"


class FreeeAuth:
    def __init__(self):
        self.client_id = os.environ.get("FREEE_CLIENT_ID")
        self.client_secret = os.environ.get("FREEE_CLIENT_SECRET")
        self.redirect_uri = os.environ.get("FREEE_REDIRECT_URI", OOB_URI)

        if not self.client_id or not self.client_secret:
            raise ValueError(
                "\n.env ファイルに FREEE_CLIENT_ID と FREEE_CLIENT_SECRET を設定してください。\n"
                ".env.example を参考に .env ファイルを作成してください。\n"
                "freee開発者コンソール: https://app.secure.freee.co.jp/developers\n"
            )

    @property
    def _is_oob(self) -> bool:
        return self.redirect_uri == OOB_URI

    def get_token(self) -> dict:
        token = self._load_token()
        if token:
            if self._is_expired(token):
                token = self._refresh_token(token)
            return token
        return self._authorize()

    def save_token(self, token: dict):
        TOKEN_FILE.write_text(json.dumps(token, ensure_ascii=False, indent=2))

    def clear_token(self):
        if TOKEN_FILE.exists():
            TOKEN_FILE.unlink()
            print("トークンをクリアしました。")

    def _load_token(self) -> dict | None:
        if not TOKEN_FILE.exists():
            return None
        try:
            return json.loads(TOKEN_FILE.read_text())
        except Exception:
            return None

    def _is_expired(self, token: dict) -> bool:
        return token.get("expires_at", 0) <= time.time() + 60

    def _refresh_token(self, token: dict) -> dict:
        print("アクセストークンを更新中...")
        resp = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": token["refresh_token"],
            },
        )
        resp.raise_for_status()
        new_token = self._add_expiry(resp.json())
        self.save_token(new_token)
        return new_token

    def _authorize(self) -> dict:
        if self._is_oob:
            code = self._authorize_oob()
        else:
            code = self._authorize_localhost()

        resp = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": code,
                "redirect_uri": self.redirect_uri,
            },
        )
        resp.raise_for_status()
        token = self._add_expiry(resp.json())
        self.save_token(token)
        print("認証完了。トークンを保存しました。\n")
        return token

    def _authorize_oob(self) -> str:
        """OOBフロー: ブラウザでコードを表示 → ユーザーがコピペ"""
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": "read",
            "prompt": "select_company",
        }
        url = f"{AUTHORIZE_URL}?{urlencode(params)}"
        print(f"\nブラウザが開きます。freeeにログインして認証を許可してください。")
        print(f"URL: {url}\n")
        webbrowser.open(url)

        print("ブラウザに表示された「認証コード」を貼り付けてください。")
        code = input("認証コード: ").strip()
        if not code:
            raise RuntimeError("認証コードが入力されませんでした。")
        return code

    def _authorize_localhost(self) -> str:
        """ローカルサーバーフロー: コールバックURLで自動取得"""
        auth_result: dict = {"code": None, "error": None}
        request_done = threading.Event()

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                params = parse_qs(parsed.query)
                if "code" in params:
                    auth_result["code"] = params["code"][0]
                    msg = "認証が完了しました。このウィンドウを閉じてください。"
                else:
                    auth_result["error"] = params.get("error", ["不明なエラー"])[0]
                    msg = f"認証エラー: {auth_result['error']}"
                body = f"<html><body><h2>{msg}</h2></body></html>".encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                request_done.set()

            def log_message(self, *args):
                pass

        port = int(self.redirect_uri.rstrip("/").rsplit(":", 1)[-1].split("/")[0])
        server = HTTPServer(("localhost", port), CallbackHandler)
        server_ready = threading.Event()

        def serve():
            server_ready.set()
            server.handle_request()

        t = threading.Thread(target=serve, daemon=True)
        t.start()
        server_ready.wait()

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": "read",
        }
        url = f"{AUTHORIZE_URL}?{urlencode(params)}"
        print(f"\nブラウザでfreeeにログインしてください:\n{url}\n")
        webbrowser.open(url)

        if not request_done.wait(timeout=120):
            raise TimeoutError("認証がタイムアウトしました（120秒）。再実行してください。")

        if auth_result["error"]:
            raise RuntimeError(f"freee認証エラー: {auth_result['error']}")
        if not auth_result["code"]:
            raise RuntimeError("認証コードを取得できませんでした。")

        return auth_result["code"]

    def _add_expiry(self, token: dict) -> dict:
        token["expires_at"] = time.time() + token.get("expires_in", 3600)
        return token
