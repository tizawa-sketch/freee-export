"""
試算表（期首累計）・前期比較試算表 CSV生成

出力ファイル:
  {output_dir}/{fiscal_year}年度第{month}月_試算表.csv
  {output_dir}/{fiscal_year}年度第{month}月_前期比較試算表.csv

列構成（試算表）:
  会計区分, 階層, 勘定科目名, 期首残高, 当期借方発生, 当期貸方発生, 期末残高

列構成（前期比較試算表）:
  会計区分, 階層, 勘定科目名, 当期期末残高, 前期期末残高, 増減額, 増減率(%)
"""

from pathlib import Path
from typing import List

from api.client import FreeeClient
from reports.base import (
    balances_to_dict,
    extract_balances,
    get_canonical_order,
    write_csv,
)


def export_trial_balance(
    client: FreeeClient,
    company_id: int,
    fiscal_year: int,
    end_month: int,
    account_items: list,
    output_dir: Path,
):
    # ── データ取得 ────────────────────────────────────────────────────────
    bs_data = client.get_trial_bs(company_id, fiscal_year, 1, end_month)
    pl_data = client.get_trial_pl(company_id, fiscal_year, 1, end_month)

    bs_balances = extract_balances(bs_data, "trial_bs")
    pl_balances = extract_balances(pl_data, "trial_pl")

    bs_two = client.get_trial_bs_two_years(company_id, fiscal_year, 1, end_month)
    pl_two = client.get_trial_pl_two_years(company_id, fiscal_year, 1, end_month)

    bs_two_balances = extract_balances(bs_two, "trial_bs_two_years")
    pl_two_balances = extract_balances(pl_two, "trial_pl_two_years")

    # ── 正規の勘定科目順序を確定 ──────────────────────────────────────────
    canonical = get_canonical_order(bs_balances, pl_balances)

    bs_dict = balances_to_dict(bs_balances)
    pl_dict = balances_to_dict(pl_balances)
    bs_two_dict = balances_to_dict(bs_two_balances)
    pl_two_dict = balances_to_dict(pl_two_balances)

    # ── 試算表 CSV ────────────────────────────────────────────────────────
    tb_headers = [
        "会計区分",
        "階層",
        "勘定科目名",
        "期首残高",
        "当期借方発生",
        "当期貸方発生",
        "期末残高",
    ]
    tb_rows = _build_trial_balance_rows(canonical, bs_dict, pl_dict)

    tb_path = output_dir / f"{fiscal_year}年度第{end_month}月_試算表.csv"
    write_csv(tb_path, tb_headers, tb_rows)

    # ── 前期比較試算表 CSV ────────────────────────────────────────────────
    comp_headers = [
        "会計区分",
        "階層",
        "勘定科目名",
        "当期期末残高",
        "前期期末残高",
        "増減額",
        "増減率(%)",
    ]
    comp_rows = _build_comparative_rows(canonical, bs_dict, pl_dict, bs_two_dict, pl_two_dict)

    comp_path = output_dir / f"{fiscal_year}年度第{end_month}月_前期比較試算表.csv"
    write_csv(comp_path, comp_headers, comp_rows)


def _build_trial_balance_rows(
    canonical: List[dict],
    bs_dict: dict,
    pl_dict: dict,
) -> List[list]:
    rows = []
    for acc in canonical:
        name = acc["name"]
        src = bs_dict if acc["sheet_type"] == "BS" else pl_dict
        b = src.get(name, {})
        rows.append(
            [
                acc["sheet_type"],
                acc["level"],
                name,
                b.get("opening_balance", 0),
                b.get("debit_amount", 0),
                b.get("credit_amount", 0),
                b.get("closing_balance", 0),
            ]
        )
    return rows


def _build_comparative_rows(
    canonical: List[dict],
    bs_dict: dict,
    pl_dict: dict,
    bs_two_dict: dict,
    pl_two_dict: dict,
) -> List[list]:
    rows = []
    for acc in canonical:
        name = acc["name"]
        if acc["sheet_type"] == "BS":
            current = bs_dict.get(name, {})
            two = bs_two_dict.get(name, {})
        else:
            current = pl_dict.get(name, {})
            two = pl_two_dict.get(name, {})

        current_val = current.get("closing_balance", 0)
        last_val = two.get("last_year_closing_balance", 0)
        diff = current_val - last_val
        ratio = round(diff / last_val * 100, 2) if last_val else ""

        rows.append(
            [
                acc["sheet_type"],
                acc["level"],
                name,
                current_val,
                last_val,
                diff,
                ratio,
            ]
        )
    return rows
