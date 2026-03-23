"""freee API クライアント"""

import time
from typing import Callable, Optional

import requests

BASE_URL = "https://api.freee.co.jp"
TOKEN_URL = "https://accounts.secure.freee.co.jp/public_api/token"


class FreeeClient:
    def __init__(
        self,
        token: dict,
        on_token_refresh: Optional[Callable] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
    ):
        self.token = token
        self.on_token_refresh = on_token_refresh
        self.client_id = client_id
        self.client_secret = client_secret

    # ── 事業所 ──────────────────────────────────────────────────────────────

    def get_companies(self) -> list:
        return self._get("/api/1/companies").get("companies", [])

    def get_company(self, company_id: int) -> dict:
        return self._get(f"/api/1/companies/{company_id}")

    # ── マスタ ──────────────────────────────────────────────────────────────

    def get_account_items(self, company_id: int) -> list:
        return self._get("/api/1/account_items", {"company_id": company_id}).get(
            "account_items", []
        )

    def get_taxes(self, company_id: int) -> list:
        return self._get(f"/api/1/taxes/companies/{company_id}").get("taxes", [])

    # ── 試算表 ───────────────────────────────────────────────────────────────

    def get_trial_bs(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_bs",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    def get_trial_pl(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_pl",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    def get_trial_bs_two_years(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_bs_two_years",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    def get_trial_pl_two_years(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_pl_two_years",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    def get_trial_bs_three_months(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_bs_three_months",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    def get_trial_pl_three_months(
        self, company_id: int, fiscal_year: int, start_month: int, end_month: int
    ) -> dict:
        return self._get(
            "/api/1/reports/trial_pl_three_months",
            {
                "company_id": company_id,
                "fiscal_year": fiscal_year,
                "start_month": start_month,
                "end_month": end_month,
                "account_item_display_type": "account_item",
            },
        )

    # ── 取引 ─────────────────────────────────────────────────────────────────

    def get_deals(
        self,
        company_id: int,
        start_date: str,
        end_date: str,
        offset: int = 0,
        limit: int = 100,
    ) -> dict:
        return self._get(
            "/api/1/deals",
            {
                "company_id": company_id,
                "start_issue_date": start_date,
                "end_issue_date": end_date,
                "offset": offset,
                "limit": limit,
                "details": "true",
            },
        )

    def get_manual_journals(
        self,
        company_id: int,
        start_date: str,
        end_date: str,
        offset: int = 0,
        limit: int = 100,
    ) -> dict:
        return self._get(
            "/api/1/manual_journals",
            {
                "company_id": company_id,
                "start_issue_date": start_date,
                "end_issue_date": end_date,
                "offset": offset,
                "limit": limit,
            },
        )

    # ── 内部 ─────────────────────────────────────────────────────────────────

    def _get(self, path: str, params: dict = None) -> dict:
        for attempt in range(4):
            resp = requests.get(
                f"{BASE_URL}{path}",
                headers={"Authorization": f"Bearer {self.token['access_token']}"},
                params=params or {},
                timeout=30,
            )

            if resp.status_code == 429:
                wait = 2 ** attempt
                print(f"  レート制限中... {wait}秒待機")
                time.sleep(wait)
                continue

            if resp.status_code == 401:
                if self.client_id and self.client_secret:
                    self._refresh_token()
                    continue
                raise RuntimeError(
                    "アクセストークンが無効です。--reauth オプションで再認証してください。"
                )

            resp.raise_for_status()
            return resp.json()

        resp.raise_for_status()
        return {}

    def _refresh_token(self):
        resp = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": self.token["refresh_token"],
            },
        )
        resp.raise_for_status()
        new_token = resp.json()
        new_token["expires_at"] = time.time() + new_token.get("expires_in", 3600)
        self.token = new_token
        if self.on_token_refresh:
            self.on_token_refresh(new_token)
