"""`emendrix.output` — the artifacts the loop exists to produce.

WATCH → FETCH → DELTA → CORROBORATE → EXPLAIN → GATE → EMIT ends in a typed document
(`graph/report.py`). This package turns that document into the two things a person and a
program actually consume, and commits both into a git repository:

1. **A Markdown changelog per act**, newest entry first, committed and diffable. This is the
   primary artifact of the project: your regulatory dependencies get the review workflow your
   code dependencies already have.
2. **Structured JSON** of the same content, versioned from the first byte because other tools
   read it.

Nothing here reads a clock, reaches a network, calls a model or knows whose corpus it is
rendering: the observation date arrives on the entry, citations were rendered by the adapter at
emit time, and the whole package renders the toy corpus exactly as it renders law. That makes the
output byte-stable, which is a requirement rather than an aesthetic preference: a changelog is
reviewed as a git diff, so a re-run that changes only ordering or a timestamp is a bug.

Layout:

- `disclaimer.py`: the not-legal-advice line, in both artifacts' shapes, on every output.
- `json_out.py`: `ChangelogEntry`, the versioned JSON document and the renderer's input.
- `counts.py`: the three-way split of the touched units, and every other count on an entry.
- `provenance.py`: the digest of what one explanation was written about, and its absence.
- `row_note.py`: which table rows a change moved, in one sentence computed from the rows.
- `markdown.py`: one amendment event, with the four properties its format forces.
- `changelog.py`: the `CHANGELOG.md` file: header, entry markers, newest version first.
- `git.py`: the git command line, scoped so it cannot touch anything but that repository.
- `repo.py`: the writer: open-or-init, write, commit, never push, idempotent.
- `repo_git.py`: the writer's git half: the two refusals, creating the repository, a commit.
- `register.py`: each act's register, the newest version's table entries, cells verbatim.
- `index_model.py`, `index.py`: the text-free change index over the committed payloads.
- `config.py`: where the repository lives: flag > environment > `watchlist.toml`.
"""

from emendrix.output.changelog import MARKER, changelog_text, header_for, split_entries
from emendrix.output.config import OUTPUT_REPO_ENV, resolve_repo_path
from emendrix.output.counts import EntryCounts
from emendrix.output.disclaimer import MARKDOWN_DISCLAIMER
from emendrix.output.git import AUTHOR_EMAIL, AUTHOR_NAME, GitError
from emendrix.output.index import act_index, index_files, root_index
from emendrix.output.index import render as render_index
from emendrix.output.index_model import INDEX_FILE, INDEX_SCHEMA, ActIndex, RootIndex
from emendrix.output.json_out import (
    DIFF_ONLY_NOTE,
    SCHEMA_VERSION,
    ChangelogEntry,
    diff_only_entry,
    entries_for,
)
from emendrix.output.markdown import (
    QUOTE_CHAR_CAP,
    TRUNCATION_MARKER,
    render_entry,
    render_standalone,
)
from emendrix.output.provenance import (
    DIGEST_PREFIX,
    EvidenceCheck,
    EvidenceDigest,
    EvidenceState,
    checked,
    digest_of,
    evidence_for,
    recorded_digests,
)
from emendrix.output.register import (
    REGISTER_FILE,
    REGISTER_SCHEMA,
    Register,
    register_for,
    register_path,
    render_register,
)
from emendrix.output.repo import (
    MARKER_FILE,
    ForeignRepository,
    NestedRepository,
    OutputRepo,
    RegisterResult,
    WriteResult,
)
from emendrix.output.row_note import row_note

__all__ = [
    "AUTHOR_EMAIL",
    "AUTHOR_NAME",
    "DIFF_ONLY_NOTE",
    "DIGEST_PREFIX",
    "INDEX_FILE",
    "INDEX_SCHEMA",
    "MARKDOWN_DISCLAIMER",
    "MARKER",
    "MARKER_FILE",
    "OUTPUT_REPO_ENV",
    "QUOTE_CHAR_CAP",
    "REGISTER_FILE",
    "REGISTER_SCHEMA",
    "SCHEMA_VERSION",
    "TRUNCATION_MARKER",
    "ActIndex",
    "ChangelogEntry",
    "EntryCounts",
    "EvidenceCheck",
    "EvidenceDigest",
    "EvidenceState",
    "ForeignRepository",
    "GitError",
    "NestedRepository",
    "OutputRepo",
    "Register",
    "RegisterResult",
    "RootIndex",
    "WriteResult",
    "act_index",
    "changelog_text",
    "checked",
    "diff_only_entry",
    "digest_of",
    "entries_for",
    "evidence_for",
    "header_for",
    "index_files",
    "recorded_digests",
    "register_for",
    "register_path",
    "render_entry",
    "render_index",
    "render_register",
    "render_standalone",
    "resolve_repo_path",
    "root_index",
    "row_note",
    "split_entries",
]
