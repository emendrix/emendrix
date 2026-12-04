"""The one outbound connection this server opens: to the search service, and nowhere else.

Its base address comes from the settings and is never written here. Each call is one request
with one attempt and a fixed timeout: the service runs beside this server, so a retry would only
delay the answer that it is not answering. Every failure (no answer, a refusal, a status other
than 200, a body that is not the expected answer) becomes an `Unavailable` naming why, never an
exception. The request carries `X-Emendrix-Surface: mcp`, which is the only thing the service's
anonymous query log records about who asked. The usage counts are posted to the service's
internal intake, which sits outside `PREFIX` because the public proxy routes only that prefix.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Final

import httpx
from pydantic import BaseModel, ValidationError

from emendrix_mcp.search_models import ChangeHit, ProvisionHit, ProvisionText, SearchAnswer
from emendrix_record.reads import Unavailable

if TYPE_CHECKING:
    from emendrix_mcp.usage import UsageRow

__all__ = ["PREFIX", "SURFACE_HEADER", "TIMEOUT_SECONDS", "USAGE_ROUTE", "Params", "SearchClient"]

PREFIX: Final = "/search/v1"
USAGE_ROUTE: Final = "/internal/v1/usage"
SURFACE_HEADER: Final = ("X-Emendrix-Surface", "mcp")
TIMEOUT_SECONDS: Final = 20.0

Params = Mapping[str, str | int | None]
"""Query parameters; a `None` is left out of the request."""


def _refusal(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and isinstance(body.get("error"), str):
        return f"the search service refused the request ({response.status_code}): {body['error']}"
    return f"the search service answered with status {response.status_code}"


class SearchClient:
    """Asks the search service at `base_url`; `transport` replaces the network in tests."""

    def __init__(self, base_url: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            transport=self._transport,
            timeout=TIMEOUT_SECONDS,
            headers=dict((SURFACE_HEADER,)),
        )

    async def _get[M: BaseModel](
        self, route: str, params: Params, model: type[M]
    ) -> M | Unavailable:
        sent = {name: str(value) for name, value in params.items() if value is not None}
        try:
            async with self._client() as client:
                response = await client.get(f"{PREFIX}/{route}", params=sent)
        except httpx.HTTPError as error:
            return Unavailable(reason=f"the search service did not answer: {type(error).__name__}")
        if response.status_code != 200:
            return Unavailable(reason=_refusal(response))
        try:
            return model.model_validate_json(response.content)
        except ValidationError:
            return Unavailable(reason="the search service's answer could not be read")

    async def provisions(self, params: Params) -> SearchAnswer[ProvisionHit] | Unavailable:
        """`GET /search/v1/provisions`: `q`, `act`, `in_force_on`, `limit`, `cursor`."""
        return await self._get("provisions", params, SearchAnswer[ProvisionHit])

    async def changes(self, params: Params) -> SearchAnswer[ChangeHit] | Unavailable:
        """`GET /search/v1/changes`: `q`, `act`, `since`, `limit`, `cursor`."""
        return await self._get("changes", params, SearchAnswer[ChangeHit])

    async def text(self, params: Params) -> ProvisionText | Unavailable:
        """`GET /search/v1/text`: `act`, `location`, `version`, `at`, `offset`, `max_chars`."""
        return await self._get("text", params, ProvisionText)

    async def add_usage(self, rows: Sequence[UsageRow]) -> Unavailable | None:
        """`POST /internal/v1/usage`: add `rows` to the stored counts; `204` is success."""
        body = {"rows": [row.model_dump(mode="json") for row in rows]}
        try:
            async with self._client() as client:
                response = await client.post(USAGE_ROUTE, json=body)
        except httpx.HTTPError as error:
            return Unavailable(reason=f"the search service did not answer: {type(error).__name__}")
        if response.status_code != 204:
            return Unavailable(reason=_refusal(response))
        return None
