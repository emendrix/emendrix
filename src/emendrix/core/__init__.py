"""`emendrix.core`: the typed vocabulary of the whole system.

Locations, provision trees, versions, changes, citations, the two clocks, the first-class
states, and the `CorpusAdapter` Protocol that is the entire seam to any specific corpus.

Pure Python and pydantic: no I/O, no network, no clock, no model, and no knowledge of any
particular body of law. Everything else in the project imports this; this imports nothing
of the project back. If a corpus-specific name ever appears in here, the seam is broken.
"""

from emendrix.core.adapter import AmendingActDoc, CorpusAdapter, QuotedProvision
from emendrix.core.alineas import alinea_set
from emendrix.core.changes import (
    Applicability,
    ApplicabilityUnchanged,
    ApplicabilityUnknown,
    ChangeType,
    Signal,
    SignalObservation,
    SignalSet,
    SignalStatus,
)
from emendrix.core.citations import Citation
from emendrix.core.claims import (
    COMPARABLE_KIND,
    GroupClaim,
    SignalClaim,
    SignalReport,
    comparable_kind,
)
from emendrix.core.delta import Change, Delta, DeltaSummary, sort_changes
from emendrix.core.edits import (
    Corrections,
    CorrectionSource,
    last_real_edit,
    same_letters,
    with_corrections,
)
from emendrix.core.entries import (
    EntryChange,
    EntryDelta,
    EntryGaps,
    EntryKind,
    EntryOrder,
    EntryTable,
    Identifier,
    KeyRef,
    TableEntry,
    TableReading,
    TableRef,
    entry_order,
)
from emendrix.core.identifiers import ActId, ProvisionRef, VersionDescriptor, VersionId
from emendrix.core.location import POINT_CODES, ProvisionLocation, normalize_location
from emendrix.core.location_codes import (
    LocationCode,
    LocationSegment,
    SegmentCode,
    UnknownCode,
)
from emendrix.core.ordering import natural_key, roman_value
from emendrix.core.provisions import (
    ComparisonText,
    DateMention,
    DeletedUnit,
    ProvisionNode,
    ProvisionText,
    ProvisionTree,
    normalize_for_comparison,
)
from emendrix.core.row_facts import RowFacts, row_facts
from emendrix.core.states import (
    ConsolidationPending,
    EnglishUnavailable,
    StructuredTextUnavailable,
    Unavailable,
)

__all__ = [
    "COMPARABLE_KIND",
    "POINT_CODES",
    "ActId",
    "AmendingActDoc",
    "Applicability",
    "ApplicabilityUnchanged",
    "ApplicabilityUnknown",
    "Change",
    "ChangeType",
    "Citation",
    "ComparisonText",
    "ConsolidationPending",
    "CorpusAdapter",
    "CorrectionSource",
    "Corrections",
    "DateMention",
    "DeletedUnit",
    "Delta",
    "DeltaSummary",
    "EnglishUnavailable",
    "EntryChange",
    "EntryDelta",
    "EntryGaps",
    "EntryKind",
    "EntryOrder",
    "EntryTable",
    "GroupClaim",
    "Identifier",
    "KeyRef",
    "LocationCode",
    "LocationSegment",
    "ProvisionLocation",
    "ProvisionNode",
    "ProvisionRef",
    "ProvisionText",
    "ProvisionTree",
    "QuotedProvision",
    "RowFacts",
    "SegmentCode",
    "Signal",
    "SignalClaim",
    "SignalObservation",
    "SignalReport",
    "SignalSet",
    "SignalStatus",
    "StructuredTextUnavailable",
    "TableEntry",
    "TableReading",
    "TableRef",
    "Unavailable",
    "UnknownCode",
    "VersionDescriptor",
    "VersionId",
    "alinea_set",
    "comparable_kind",
    "entry_order",
    "last_real_edit",
    "natural_key",
    "normalize_for_comparison",
    "normalize_location",
    "roman_value",
    "row_facts",
    "same_letters",
    "sort_changes",
    "with_corrections",
]
