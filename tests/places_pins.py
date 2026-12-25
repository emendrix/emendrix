"""What the range and chapter tests are pinned to: pairs annotated by more than plain articles.

A directory of its own, because tests over the main fixture set glob its packages and pin the
counts. Refetched by `uv run python -m emendrix.eu.fetch_fixtures --set places`.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from emendrix.eu.cache import FixtureResponseCache
from emendrix.eu.cellar import CellarClient
from emendrix.eu.http import CellarHttp

PLACES_DIR = Path(__file__).resolve().parent / "fixtures" / "eu" / "places"
PLACES_OBSERVED_ON = date(2026, 12, 24)

CRR = "32013R0575"
CRR_2020 = "02013R0575-20201228"
CRR_2021_JUNE = "02013R0575-20210629"
CRR_2021_SEPTEMBER = "02013R0575-20210930"
CRR_2026 = "02013R0575-20260626"
CRR_2027 = "02013R0575-20270101"
CRR_AMENDER = "32026R1221"
CABLEWAYS = "32016R0424"
CABLEWAYS_2016 = "02016R0424-20160331"
CABLEWAYS_2026 = "02016R0424-20260529"
CABLEWAYS_AMENDER = "32024R2748"
ACCREDITATION = "32008R0765"
ACCREDITATION_2021 = "02008R0765-20210716"
ACCREDITATION_AMENDER = "32019R1020"
RATING_AGENCIES = "32009R1060"
RATING_AGENCIES_2009 = "02009R1060-20091207"
RATING_AGENCIES_2011 = "02009R1060-20110601"
RATING_AGENCIES_AMENDER = "32011R0513"
EBA = "32010R1093"
EBA_2013 = "02010R1093-20131030"
EBA_AMENDER = "32013R1022"
PLANT_HEALTH = "32016R2031"
PLANT_HEALTH_2019 = "02016R2031-20191214"
PLANT_HEALTH_AMENDER = "32017R0625"

PLACES_PAIRS = (
    (CRR, CRR_2026, CRR_2027),
    (CABLEWAYS, CABLEWAYS_2016, CABLEWAYS_2026),
    (ACCREDITATION, ACCREDITATION, ACCREDITATION_2021),
    (RATING_AGENCIES, RATING_AGENCIES_2009, RATING_AGENCIES_2011),
    (EBA, EBA, EBA_2013),
    (PLANT_HEALTH, PLANT_HEALTH, PLANT_HEALTH_2019),
)
"""Act, version before, version after. An act's own CELEX is its text as published."""


def places_client() -> CellarClient:
    """A client that answers from the committed documents and cannot open a socket."""
    http = CellarHttp(cache=FixtureResponseCache(PLACES_DIR))
    return CellarClient(http, observed_on=PLACES_OBSERVED_ON)
