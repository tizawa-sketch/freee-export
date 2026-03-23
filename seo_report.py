#!/usr/bin/env python3
"""
Search Console SEOレポート → ChatWork通知

使用例:
  python seo_report.py --site https://example.com/
  python seo_report.py --site https://example.com/ --days 7
"""

import argparse
import sys

from api.search_console import SearchConsoleClient
from notify.chatwork import ChatWorkNotifier


def main():
    parser = argparse.ArgumentParser(description="SEOレポートをChatWorkに送信")
    parser.add_argument("--site", required=True, help="Search ConsoleのサイトURL")
    parser.add_argument("--days", type=int, default=28, help="集計日数 (デフォルト: 28)")
    args = parser.parse_args()

    print("Search Console 認証中...")
    client = SearchConsoleClient().authenticate()

    print(f"データ取得中: {args.site} (直近{args.days}日)")
    summary = client.get_summary(args.site, days=args.days)

    print("ChatWorkに送信中...")
    notifier = ChatWorkNotifier()
    ok = notifier.send_seo_report(summary)

    if ok:
        print("送信完了")
    else:
        print("送信失敗", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
