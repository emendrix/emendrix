"""What the instruction reading tests are pinned to: amending acts with wording easy to misread.

A directory of its own, because tests over the main fixture set glob its packages and pin the
counts. Refetched by `uv run python -m emendrix.eu.fetch_fixtures --set instructions`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from emendrix.eu.cache import FixtureResponseCache
from emendrix.eu.cellar import CellarClient
from emendrix.eu.http import CellarHttp

INSTRUCTIONS_DIR = Path(__file__).resolve().parent / "fixtures" / "eu" / "instructions"
INSTRUCTIONS_OBSERVED_ON = date(2026, 12, 25)

CLP_AMENDER_2009 = "32009R0790"
CLP_AMENDER_2011 = "32011R0286"
CRR_AMENDER_2019 = "32019R0876"
CRR_AMENDER_2021 = "32021R0424"
SRM_AMENDER = "32019R0877"
EMIR_AMENDER = "32019R2099"
BIOCIDES_AMENDER = "32021R0525"
COSMETICS_AMENDER = "32021R0850"
MARKETS_AMENDER = "32021R2117"
CSDR_AMENDER = "32023R2845"
EIDAS_AMENDER = "32024R1183"
PROSPECTUS_AMENDER = "32024R2809"
CLP_AMENDER_2024 = "32024R2865"
DEFORESTATION_AMENDER = "32025R2650"

EIDAS = "32014R0910"
EIDAS_2024 = "02014R0910-20240520"
COSMETICS = "32009R1223"
COSMETICS_2021_MAY = "02009R1223-20210526"
COSMETICS_2021_JUNE = "02009R1223-20210617"
PROSPECTUS = "32017R1129"
PROSPECTUS_2024_JANUARY = "02017R1129-20240109"
PROSPECTUS_2024_DECEMBER = "02017R1129-20241204"

INSTRUCTION_PAIRS = (
    (EIDAS, EIDAS, EIDAS_2024),
    (COSMETICS, COSMETICS_2021_MAY, COSMETICS_2021_JUNE),
    (PROSPECTUS, PROSPECTUS_2024_JANUARY, PROSPECTUS_2024_DECEMBER),
)
"""Act, version before, version after. An act's own CELEX is its text as published."""


def instructions_client() -> CellarClient:
    """A client that answers from the committed documents and cannot open a socket."""
    http = CellarHttp(cache=FixtureResponseCache(INSTRUCTIONS_DIR))
    return CellarClient(http, observed_on=INSTRUCTIONS_OBSERVED_ON)
