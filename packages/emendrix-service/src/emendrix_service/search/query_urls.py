"""The addresses a result carries, and the act filter a caller names an act by.

Every address is absolute: one the catalogue wrote as a path is put on the site's own address.
None is ever a search address; a result leads to a published page or to the authority's text.
"""

from __future__ import annotations

from emendrix_service.search.query_rows import ActFilter, ChangeDetail, NodeDetail

__all__ = ["absolute", "act_filter", "authority", "join_fragment"]


def act_filter(act: str) -> ActFilter:
    """`corpus/key` as both parts, and a bare key as any corpus's act of that key."""
    corpus, slash, key = act.strip().partition("/")
    return (corpus, key) if slash else (None, corpus)


def absolute(site_url: str, url: str) -> str:
    """`url` as an absolute address: as it is when it carries a scheme, else on `site_url`;
    '' stays ''."""
    if not url or "://" in url:
        return url
    return f"{site_url}/{url.lstrip('/')}"


def join_fragment(url: str | None, fragment: str | None) -> str:
    """`url#fragment`, `url` alone without a fragment, '' without `url`."""
    if not url:
        return ""
    return f"{url}#{fragment}" if fragment else url


def authority(detail: NodeDetail | ChangeDetail | None) -> str:
    """The authority's text at the unit a result belongs to; '' when its document is unknown."""
    return "" if detail is None else join_fragment(detail.document_url, detail.fragment)
