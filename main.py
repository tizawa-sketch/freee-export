#!/usr/bin/env python3
"""
freee会計 CSV出力ツール

使用例:
  python main.py --month 3
  python main.py --month 3 --fiscal-year 2024
  python main.py --month 12 --output-dir /tmp/reports
  python main.py --month 3 --reauth   # 再認証
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from auth.oauth2 import FreeeAuth
from api.client import FreeeClient
from reports.base import get_fiscal_start_date
from reports.trial_balance import export_trial_balance
from reports.monthly import export_monthly_transition
from reports.tax import export_tax_classification


def main():
    parser = argparse.ArgumentParser(
        description="freee会計 CSV出力ツール",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--month",
        type=int,
        required=True,
        choices=range(1, 13),
        metavar="1-12",
        help="期首からの対象月数 (1-12)",
    )
    parser.add_argument(
        "--fiscal-year",
        type=int,
        help="会計年度 (省略時: 現在の年度を自動判定)",
    )
    parser.add_argument(
        "--company-id",
        type=int,
        help="事業所ID (省略時: 一覧から選択)",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="出力ディレクトリ (デフォルト: output)",
    )
    parser.add_argument(
        "--reauth",
        action="store_true",
        help="強制再認証 (.token.json を削除して再認証)",
    )
    args = parser.parse_args()

    # ── 認証 ───────────────────────────────────────────────────────────────
    auth = FreeeAuth()
    if args.reauth:
        auth.clear_token()

    print("freee 認証中...")
    token = auth.get_token()

    client = FreeeClient(
        token,
        on_token_refresh=auth.save_token,
        client_id=os.environ.get("FREEE_CLIENT_ID"),
        client_secret=os.environ.get("FREEE_CLIENT_SECRET"),
    )

    # ── 事業所選択 ──────────────────────────────────────────────────────────
    company_id = args.company_id or _select_company(client)

    # ── 会計年度の決定 ───────────────────────────────────────────────────────
    fiscal_year = args.fiscal_year
    if not fiscal_year:
        company_info = client.get_company(company_id)
        fiscal_year = _get_current_fiscal_year(company_info)
    else:
        company_info = client.get_company(company_id)

    fiscal_start = get_fiscal_start_date(company_info, fiscal_year)
    print(f"会計年度: {fiscal_year}年度  (期首: {fiscal_start})")
    print(f"対象期間: 第1月〜第{args.month}月\n")

    # ── 出力ディレクトリ作成 ──────────────────────────────────────────────
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── 勘定科目マスタ（各レポートに渡す） ───────────────────────────────────
    print("勘定科目マスタを取得中...")
    account_items = client.get_account_items(company_id)

    # ── レポート出力 ──────────────────────────────────────────────────────
    print("\n[1/3] 試算表・前期比較試算表を生成中...")
    export_trial_balance(
        client, company_id, fiscal_year, args.month, account_items, output_dir
    )

    print("\n[2/3] 月別推移表を生成中...")
    export_monthly_transition(
        client, company_id, fiscal_year, args.month, account_items, output_dir
    )

    print("\n[3/3] 消費税区分表を生成中...")
    export_tax_classification(
        client, company_id, fiscal_year, args.month, account_items, output_dir
    )

    print(f"\n完了: {output_dir.resolve()}/")
    print("出力ファイル:")
    for f in sorted(output_dir.glob(f"{fiscal_year}年度第{args.month}月_*.csv")):
        size_kb = f.stat().st_size / 1024
        print(f"  {f.name}  ({size_kb:.1f} KB)")


# ── ヘルパー ──────────────────────────────────────────────────────────────────


def _select_company(client: FreeeClient) -> int:
    companies = client.get_companies()
    if not companies:
        print("エラー: アクセスできる事業所が見つかりません。", file=sys.stderr)
        sys.exit(1)

    if len(companies) == 1:
        c = companies[0]
        print(f"事業所: {c['display_name']} (ID: {c['id']})")
        return c["id"]

    print("\n事業所を選択してください:")
    for i, c in enumerate(companies, 1):
        print(f"  {i}. {c['display_name']} (ID: {c['id']})")

    while True:
        try:
            choice = int(input("\n番号を入力: ").strip()) - 1
            if 0 <= choice < len(companies):
                return companies[choice]["id"]
        except (ValueError, KeyboardInterrupt):
            print("\n中断しました。")
            sys.exit(0)


def _get_current_fiscal_year(company_info: dict) -> int:
    today = datetime.today().date()
    company = company_info.get("company", company_info)
    for fy in company.get("fiscal_years", []):
        start = fy.get("start_date", "")
        end = fy.get("end_date", "")
        if start and end:
            from datetime import date
            if date.fromisoformat(start) <= today <= date.fromisoformat(end):
                return fy["fiscal_year"]
    # フォールバック
    return datetime.today().year


if __name__ == "__main__":
    main()
