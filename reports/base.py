"""レポート共通ユーティリティ"""

import csv
from datetime import date, timedelta
from pathlib import Path
from typing import Any, List


def write_csv(path: Path, headers: List[str], rows: List[List[Any]]):
    """UTF-8 BOM形式でCSVを書き出す"""
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)
    print(f"  → {path.name}  ({len(rows)} 行)")


def extract_balances(report_data: dict, key: str) -> list:
    """試算表レスポンスから balances リストを取得"""
    return report_data.get(key, {}).get("balances", [])


def balances_to_dict(balances: list) -> dict:
    """account_item_name をキーに balance エントリを辞書化"""
    return {b["account_item_name"]: b for b in balances if "account_item_name" in b}


def get_canonical_order(bs_balances: list, pl_balances: list) -> List[dict]:
    """
    BSとPLの試算表レスポンスから、全勘定科目の正規順序リストを返す。
    各要素: {name, level, parent_category, sheet_type}
    """
    seen = set()
    result = []

    for balances, sheet_type in ((bs_balances, "BS"), (pl_balances, "PL")):
        for b in balances:
            name = b.get("account_item_name", "")
            if name and name not in seen:
                seen.add(name)
                result.append(
                    {
                        "name": name,
                        "level": b.get("hierarchy_level", 1),
                        "parent_category": b.get("parent_account_category_name", ""),
                        "sheet_type": sheet_type,
                    }
                )

    return result


def fiscal_month_to_date_range(
    fiscal_year_start_date: str, fiscal_month: int
) -> tuple[str, str]:
    """
    会計年度開始日 (YYYY-MM-DD) と期中の月番号から
    その月の開始日・終了日 (YYYY-MM-DD) を返す。

    例: start_date="2024-04-01", fiscal_month=1 → ("2024-04-01", "2024-04-30")
        start_date="2024-04-01", fiscal_month=3 → ("2024-06-01", "2024-06-30")
    """
    start = date.fromisoformat(fiscal_year_start_date)
    # 月をずらす（月をまたぐときは年も繰り上げ）
    month = start.month + fiscal_month - 1
    year = start.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1

    first_day = date(year, month, 1)
    # 翌月の1日 - 1日 = 末日
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(days=1)

    return first_day.isoformat(), last_day.isoformat()


def fiscal_period_end_date(fiscal_year_start_date: str, fiscal_month: int) -> str:
    """期首からfiscal_month月までの期末日を返す"""
    _, end = fiscal_month_to_date_range(fiscal_year_start_date, fiscal_month)
    return end


def fiscal_period_start_date(fiscal_year_start_date: str) -> str:
    return fiscal_year_start_date


def get_fiscal_start_date(company_info: dict, fiscal_year: int) -> str:
    """
    company_info レスポンスから指定した fiscal_year の開始日を返す。
    見つからなければ {fiscal_year}-01-01 を返す。
    """
    company = company_info.get("company", company_info)
    for fy in company.get("fiscal_years", []):
        if fy.get("fiscal_year") == fiscal_year:
            return fy.get("start_date", f"{fiscal_year}-01-01")
    return f"{fiscal_year}-01-01"
