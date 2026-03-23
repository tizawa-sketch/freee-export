"""
月別推移表 CSV生成

出力ファイル:
  {output_dir}/{fiscal_year}年度第{end_month}月_月別推移表.csv

列構成:
  会計区分, 階層, 勘定科目名, [第1月, 第2月, ..., 第N月], 累計

月ごとに trial_pl / trial_bs を個別に取得し組み立てる。
  BS: 各月の closing_balance（月末残高）
  PL: 各月の credit_amount - debit_amount（当月純発生額）
"""

from pathlib import Path
from typing import Dict, List

from api.client import FreeeClient
from reports.base import (
    balances_to_dict,
    extract_balances,
    get_canonical_order,
    write_csv,
)


def export_monthly_transition(
    client: FreeeClient,
    company_id: int,
    fiscal_year: int,
    end_month: int,
    account_items: list,
    output_dir: Path,
):
    # ── 正規順序確立のため累計試算表を取得 ─────────────────────────────────
    bs_base = extract_balances(
        client.get_trial_bs(company_id, fiscal_year, 1, end_month), "trial_bs"
    )
    pl_base = extract_balances(
        client.get_trial_pl(company_id, fiscal_year, 1, end_month), "trial_pl"
    )
    canonical = get_canonical_order(bs_base, pl_base)

    # ── 月別データを取得 ──────────────────────────────────────────────────
    # monthly_bs[m] = {account_name: balance_dict}
    # monthly_pl[m] = {account_name: balance_dict}
    monthly_bs: Dict[int, dict] = {}
    monthly_pl: Dict[int, dict] = {}

    for m in range(1, end_month + 1):
        print(f"  月別データ取得中: 第{m}月...")
        bs_m = extract_balances(
            client.get_trial_bs(company_id, fiscal_year, m, m), "trial_bs"
        )
        pl_m = extract_balances(
            client.get_trial_pl(company_id, fiscal_year, m, m), "trial_pl"
        )
        monthly_bs[m] = balances_to_dict(bs_m)
        monthly_pl[m] = balances_to_dict(pl_m)

    # ── CSV 構築 ───────────────────────────────────────────────────────────
    month_labels = [f"第{m}月" for m in range(1, end_month + 1)]
    headers = ["会計区分", "階層", "勘定科目名"] + month_labels + ["累計"]
    rows = []

    for acc in canonical:
        name = acc["name"]
        sheet = acc["sheet_type"]
        monthly_vals = []

        for m in range(1, end_month + 1):
            src = monthly_bs[m] if sheet == "BS" else monthly_pl[m]
            b = src.get(name, {})
            if sheet == "BS":
                # BSは月末残高
                val = b.get("closing_balance", 0)
            else:
                # PLは当月発生額（貸方 - 借方）
                val = b.get("credit_amount", 0) - b.get("debit_amount", 0)
            monthly_vals.append(val)

        if sheet == "BS":
            # BS累計 = 最終月の月末残高
            total = monthly_vals[-1] if monthly_vals else 0
        else:
            # PL累計 = 各月の合計
            total = sum(monthly_vals)

        rows.append([sheet, acc["level"], name] + monthly_vals + [total])

    path = output_dir / f"{fiscal_year}年度第{end_month}月_月別推移表.csv"
    write_csv(path, headers, rows)
