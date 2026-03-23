"""
消費税区分表 CSV生成

出力ファイル:
  {output_dir}/{fiscal_year}年度第{end_month}月_消費税区分表.csv

列構成:
  会計区分, 階層, 勘定科目名, [税区分1, 税区分2, ...], 合計

取引（deals）と振替伝票（manual_journals）を全件取得し、
勘定科目 × 消費税区分 のピボット集計を行う。
"""

from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

from api.client import FreeeClient
from reports.base import (
    extract_balances,
    get_canonical_order,
    get_fiscal_start_date,
    fiscal_month_to_date_range,
    write_csv,
)


def export_tax_classification(
    client: FreeeClient,
    company_id: int,
    fiscal_year: int,
    end_month: int,
    account_items: list,
    output_dir: Path,
):
    # ── 会計年度の期間を確定 ─────────────────────────────────────────────
    company_info = client.get_company(company_id)
    fiscal_start = get_fiscal_start_date(company_info, fiscal_year)
    _, period_end = fiscal_month_to_date_range(fiscal_start, end_month)

    # ── 正規の勘定科目順序を取得（試算表から流用） ─────────────────────────
    bs_base = extract_balances(
        client.get_trial_bs(company_id, fiscal_year, 1, end_month), "trial_bs"
    )
    pl_base = extract_balances(
        client.get_trial_pl(company_id, fiscal_year, 1, end_month), "trial_pl"
    )
    canonical = get_canonical_order(bs_base, pl_base)
    canonical_names = [acc["name"] for acc in canonical]

    # ── 消費税コードマスタ取得 ────────────────────────────────────────────
    taxes = client.get_taxes(company_id)
    tax_name_map: Dict[int, str] = {t["code"]: t["name_ja"] for t in taxes}

    # ── 集計テーブル: {account_name: {tax_name: amount}} ─────────────────
    # amount = 貸方 - 借方（符号は会計区分に依存するが金額として集計）
    agg: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    # 取引
    print("  取引データ集計中...")
    _aggregate_deals(
        client, company_id, fiscal_start, period_end, tax_name_map, agg
    )

    # 振替伝票
    print("  振替伝票データ集計中...")
    _aggregate_manual_journals(
        client, company_id, fiscal_start, period_end, tax_name_map, agg
    )

    # ── 税区分の列を確定（出現順でソート） ──────────────────────────────────
    all_tax_names: List[str] = _sorted_tax_names(agg, taxes)

    # ── CSV 構築 ───────────────────────────────────────────────────────────
    headers = ["会計区分", "階層", "勘定科目名"] + all_tax_names + ["合計"]
    rows = []

    for acc in canonical:
        name = acc["name"]
        tax_row = agg.get(name, {})
        vals = [tax_row.get(t, 0) for t in all_tax_names]
        total = sum(vals)
        rows.append([acc["sheet_type"], acc["level"], name] + vals + [total])

    # 金額0の行も残す（全て0でも勘定科目列を揃えるため）
    path = output_dir / f"{fiscal_year}年度第{end_month}月_消費税区分表.csv"
    write_csv(path, headers, rows)


# ── 内部関数 ──────────────────────────────────────────────────────────────────


def _aggregate_deals(
    client: FreeeClient,
    company_id: int,
    start_date: str,
    end_date: str,
    tax_name_map: Dict[int, str],
    agg: Dict[str, Dict[str, int]],
):
    offset = 0
    limit = 100
    while True:
        data = client.get_deals(company_id, start_date, end_date, offset, limit)
        deals = data.get("deals", [])
        if not deals:
            break
        for deal in deals:
            for detail in deal.get("details", []):
                item_name = detail.get("account_item_name", "")
                tax_code = detail.get("tax_code")
                amount = detail.get("amount", 0)
                if item_name and tax_code is not None:
                    tax_name = tax_name_map.get(tax_code, f"税区分{tax_code}")
                    agg[item_name][tax_name] += amount
        # ページネーション
        total = data.get("meta", {}).get("total_count", len(deals))
        offset += limit
        if offset >= total:
            break


def _aggregate_manual_journals(
    client: FreeeClient,
    company_id: int,
    start_date: str,
    end_date: str,
    tax_name_map: Dict[int, str],
    agg: Dict[str, Dict[str, int]],
):
    offset = 0
    limit = 100
    while True:
        data = client.get_manual_journals(
            company_id, start_date, end_date, offset, limit
        )
        journals = data.get("manual_journals", [])
        if not journals:
            break
        for journal in journals:
            for detail in journal.get("details", []):
                item_name = detail.get("account_item_name", "")
                tax_code = detail.get("tax_code")
                amount = detail.get("amount", 0)
                if item_name and tax_code is not None:
                    tax_name = tax_name_map.get(tax_code, f"税区分{tax_code}")
                    agg[item_name][tax_name] += amount
        total = data.get("meta", {}).get("total_count", len(journals))
        offset += limit
        if offset >= total:
            break


def _sorted_tax_names(
    agg: Dict[str, Dict[str, int]],
    taxes: list,
) -> List[str]:
    """
    マスタの順序を優先しつつ、集計に出現した税区分名のリストを返す。
    """
    master_names = [t["name_ja"] for t in taxes]
    used = set()
    for v in agg.values():
        used.update(v.keys())

    result = [n for n in master_names if n in used]
    # マスタにない名前は末尾に追加
    for n in used:
        if n not in result:
            result.append(n)
    return result
