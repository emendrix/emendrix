"""What the deletion tests are pinned to: consolidations that still print what they delete.

A directory of its own, because tests over the main fixture set glob its packages and pin the
counts. Refetched by `uv run python -m emendrix.eu.fetch_fixtures --set deletions`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from emendrix.eu.cache import FixtureResponseCache
from emendrix.eu.cellar import CellarClient
from emendrix.eu.http import CellarHttp

DELETIONS_DIR = Path(__file__).resolve().parent / "fixtures" / "eu" / "deletions"
DELETIONS_OBSERVED_ON = date(2026, 12, 24)

ACCREDITATION = "32008R0765"
ACCREDITATION_2021 = "02008R0765-20210716"
EIDAS = "32014R0910"
EIDAS_2024_MAY = "02014R0910-20240520"
EIDAS_2024_OCTOBER = "02014R0910-20241018"
CONSTRUCTION = "32011R0305"
CONSTRUCTION_2024 = "02011R0305-20241117"
CONSTRUCTION_2026 = "02011R0305-20260108"
SHORT_SELLING = "32012R0236"
SHORT_SELLING_2014 = "02012R0236-20140917"
SHORT_SELLING_DELETED = "02012R0236-20240109"
SHORT_SELLING_REINSERTED = "02012R0236-20240116"
MIFIR = "32014R0600"
MIFIR_2024 = "02014R0600-20240328"
POPS = "32019R1021"
POPS_2026 = "02019R1021-20261216"
POPS_PFOS_AMENDER = "32025R0718"
POPS_PFOA_2023_AMENDER = "32023R0866"
POPS_PFOA_2025_AMENDER = "32025R1399"


def deletions_client() -> CellarClient:
    """A client that answers from the committed documents and cannot open a socket."""
    http = CellarHttp(cache=FixtureResponseCache(DELETIONS_DIR))
    return CellarClient(http, observed_on=DELETIONS_OBSERVED_ON)
