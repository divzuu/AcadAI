"""Minimal async PostgREST client for Supabase.

Every request carries the *student's own* JWT, so Postgres evaluates Row Level
Security as that student. The API therefore never needs the service-role key.
"""
import logging
from typing import Any

import httpx
from fastapi import HTTPException, Request

log = logging.getLogger("acadai.db")


class SupabaseREST:
    def __init__(self, base_url: str, anon_key: str, client: httpx.AsyncClient) -> None:
        self._rest = f"{base_url}/rest/v1"
        self._anon_key = anon_key
        self._client = client

    def _headers(self, token: str, prefer: str | None) -> dict[str, str]:
        headers = {
            "apikey": self._anon_key,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    async def _request(
        self,
        method: str,
        table: str,
        token: str,
        *,
        params: dict[str, str] | None = None,
        json: Any = None,
        prefer: str | None = None,
    ) -> list[dict[str, Any]]:
        try:
            resp = await self._client.request(
                method,
                f"{self._rest}/{table}",
                params=params,
                json=json,
                headers=self._headers(token, prefer),
            )
        except httpx.HTTPError as exc:
            log.error("Supabase %s request to %s failed (%s): %r", method, table, type(exc).__name__, exc)
            raise HTTPException(status_code=502, detail="Database is unreachable") from exc
        if resp.is_success:
            return resp.json() if resp.content else []
        self._raise(resp)
        return []  # unreachable

    @staticmethod
    def _raise(resp: httpx.Response) -> None:
        detail = "Database error"
        try:
            detail = resp.json().get("message") or detail
        except (ValueError, AttributeError):
            pass
        code = resp.status_code
        log.warning("Supabase returned %s: %s", code, detail)
        if code == 401:
            raise HTTPException(status_code=401, detail="Session rejected. Sign in again.")
        if code == 403:
            raise HTTPException(status_code=403, detail="You are not allowed to do that.")
        if code == 404:
            raise HTTPException(status_code=404, detail="Not found")
        if code == 409:
            raise HTTPException(status_code=409, detail=detail)
        if 400 <= code < 500:
            raise HTTPException(status_code=400, detail=detail)
        raise HTTPException(status_code=502, detail="Database error")

    async def select(self, table: str, token: str, params: dict[str, str] | None = None):
        return await self._request("GET", table, token, params=params)

    async def insert(
        self, table: str, token: str, rows: Any, *, ignore_duplicates: bool = False
    ) -> list[dict[str, Any]]:
        prefer = "return=representation"
        if ignore_duplicates:
            prefer += ",resolution=ignore-duplicates"
        return await self._request("POST", table, token, json=rows, prefer=prefer)

    async def update(
        self, table: str, token: str, match: dict[str, str], values: dict[str, Any]
    ) -> list[dict[str, Any]]:
        params = {col: f"eq.{val}" for col, val in match.items()}
        return await self._request(
            "PATCH", table, token, params=params, json=values, prefer="return=representation"
        )

    async def delete(self, table: str, token: str, match: dict[str, str]) -> list[dict[str, Any]]:
        params = {col: f"eq.{val}" for col, val in match.items()}
        return await self._request(
            "DELETE", table, token, params=params, prefer="return=representation"
        )


def get_db(request: Request) -> SupabaseREST:
    return request.app.state.db
