"""
Google Search Console API クライアント

使用例:
  from api.search_console import SearchConsoleClient
  client = SearchConsoleClient()
  client.authenticate()
  data = client.get_search_analytics("https://example.com/", days=28)
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
CLIENT_SECRET_FILE = Path(__file__).parent.parent / "client_secret.json"
TOKEN_FILE = Path(__file__).parent.parent / "gsc_token.json"


class SearchConsoleClient:
    def __init__(self):
        self.service = None

    def authenticate(self):
        """OAuth2認証を行い、Search Console APIサービスを初期化する。"""
        creds = None

        if TOKEN_FILE.exists():
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not CLIENT_SECRET_FILE.exists():
                    raise FileNotFoundError(
                        f"client_secret.json が見つかりません: {CLIENT_SECRET_FILE}"
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(CLIENT_SECRET_FILE), SCOPES
                )
                creds = flow.run_local_server(port=0)

            TOKEN_FILE.write_text(creds.to_json())

        self.service = build("searchconsole", "v1", credentials=creds)
        return self

    def list_sites(self) -> list[dict]:
        """登録済みサイト一覧を返す。"""
        result = self.service.sites().list().execute()
        return result.get("siteEntry", [])

    def get_search_analytics(
        self,
        site_url: str,
        days: int = 28,
        dimensions: list[str] | None = None,
        row_limit: int = 1000,
    ) -> list[dict]:
        """
        検索パフォーマンスデータを取得する。

        Args:
            site_url: Search Consoleに登録したサイトURL
            days: 直近何日分を取得するか
            dimensions: 集計軸 (例: ["query", "page", "date"])
            row_limit: 最大取得行数

        Returns:
            rows のリスト (keys, clicks, impressions, ctr, position)
        """
        if dimensions is None:
            dimensions = ["query", "page"]

        end_date = datetime.today().date() - timedelta(days=3)  # 反映ラグ考慮
        start_date = end_date - timedelta(days=days - 1)

        body = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "dimensions": dimensions,
            "rowLimit": row_limit,
        }

        result = (
            self.service.searchanalytics()
            .query(siteUrl=site_url, body=body)
            .execute()
        )
        return result.get("rows", [])

    def get_summary(self, site_url: str, days: int = 28) -> dict:
        """
        サイト全体のサマリー（合計クリック・表示回数・平均順位）を返す。
        """
        rows = self.get_search_analytics(site_url, days=days, dimensions=["date"])
        if not rows:
            return {"clicks": 0, "impressions": 0, "ctr": 0.0, "position": 0.0}

        total_clicks = sum(r.get("clicks", 0) for r in rows)
        total_impressions = sum(r.get("impressions", 0) for r in rows)
        avg_ctr = sum(r.get("ctr", 0) for r in rows) / len(rows)
        avg_position = sum(r.get("position", 0) for r in rows) / len(rows)

        return {
            "clicks": total_clicks,
            "impressions": total_impressions,
            "ctr": round(avg_ctr * 100, 2),
            "position": round(avg_position, 1),
            "period_days": days,
            "site_url": site_url,
        }
