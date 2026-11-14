"""Every table of the four schemas, in one namespace, registered on `Base.metadata`.

The declarations are split by schema (`tables_app`, `tables_content`, `tables_notify`,
`tables_search`) so no module passes the line cap; importing this module is what puts all of them
on the metadata the migrations and the test harness read.
"""

from __future__ import annotations

from emendrix_service.db.base import Base
from emendrix_service.db.tables_app import (
    AuditLog,
    Consent,
    Delivery,
    LoginToken,
    MailEvent,
    Match,
    Outbox,
    Suppression,
    User,
    UserSession,
    WatchItem,
    Watchlist,
)
from emendrix_service.db.tables_content import Act, Change, Event, Load, Provision, TableHit
from emendrix_service.db.tables_notify import Announced
from emendrix_service.db.tables_search import (
    Anchor,
    ChangeDoc,
    Embedding,
    IndexRun,
    LoggedQuery,
    Page,
    SearchText,
    Tree,
    Unit,
    Verbatim,
    Version,
)

__all__ = [
    "Act",
    "Anchor",
    "Announced",
    "AuditLog",
    "Base",
    "Change",
    "ChangeDoc",
    "Consent",
    "Delivery",
    "Embedding",
    "Event",
    "IndexRun",
    "Load",
    "LoggedQuery",
    "LoginToken",
    "MailEvent",
    "Match",
    "Outbox",
    "Page",
    "Provision",
    "SearchText",
    "Suppression",
    "TableHit",
    "Tree",
    "Unit",
    "User",
    "UserSession",
    "Verbatim",
    "Version",
    "WatchItem",
    "Watchlist",
]
