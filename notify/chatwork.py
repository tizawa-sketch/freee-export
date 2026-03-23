"""
ChatWork 通知モジュール

環境変数:
  CHATWORK_API_TOKEN : ChatWork APIトークン
  CHATWORK_ROOM_ID   : 送信先ルームID

使用例:
  from notify.chatwork import ChatWorkNotifier
  notifier = ChatWorkNotifier()
  notifier.send("処理が完了しました")
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()

CHATWORK_API_BASE = "https://api.chatwork.com/v2"


class ChatWorkNotifier:
    def __init__(
        self,
        api_token: str | None = None,
        room_id: str | None = None,
    ):
        self.api_token = api_token or os.environ.get("CHATWORK_API_TOKEN")
        self.room_id = room_id or os.environ.get("CHATWORK_ROOM_ID")

        if not self.api_token:
            raise ValueError("CHATWORK_API_TOKEN が設定されていません")
        if not self.room_id:
            raise ValueError("CHATWORK_ROOM_ID が設定されていません")

    def send(self, message: str) -> bool:
        """
        ChatWorkルームにメッセージを送信する。

        Args:
            message: 送信するテキスト

        Returns:
            成功時 True、失敗時 False
        """
        url = f"{CHATWORK_API_BASE}/rooms/{self.room_id}/messages"
        headers = {"X-ChatWorkToken": self.api_token}
        data = {"body": message, "self_unread": 0}

        try:
            resp = requests.post(url, headers=headers, data=data, timeout=10)
            resp.raise_for_status()
            return True
        except requests.RequestException as e:
            print(f"[ChatWork] 送信失敗: {e}")
            return False

    def send_seo_report(self, summary: dict) -> bool:
        """
        Search Consoleサマリーをレポート形式で送信する。

        Args:
            summary: SearchConsoleClient.get_summary() の戻り値
        """
        site = summary.get("site_url", "-")
        days = summary.get("period_days", "-")
        clicks = summary.get("clicks", 0)
        impressions = summary.get("impressions", 0)
        ctr = summary.get("ctr", 0.0)
        position = summary.get("position", 0.0)

        message = (
            f"[SEOレポート] {site}\n"
            f"集計期間: 直近 {days} 日間\n"
            f"─────────────────\n"
            f"クリック数   : {clicks:,}\n"
            f"表示回数     : {impressions:,}\n"
            f"クリック率   : {ctr}%\n"
            f"平均掲載順位 : {position} 位\n"
        )
        return self.send(message)
