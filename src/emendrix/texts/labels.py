"""Each act's alinea sets, from the text store into the changelog repository as `labels/`.

A label leaves out an alinea the act does not print before a point, and to know which alineas
an act prints it needs the version's alinea set (`emendrix.core.alineas`), which only a whole
tree can give. Pages are built from the changelog repository, which holds no tree, so the sets
are computed here from every stored version and committed as one small file per act,
`labels/<corpus>-<key>.json` at the repository root beside `twins/`, where no
`<corpus>/<act>/...` glob ever meets it. The file holds coordinates only, never a word of
provision text, and is rebuilt from the store at any time.

A version that will not read is left out of the file and counted, so its labels keep every
level: unknown means today's form. The file is written byte-stably and committed only when its
bytes move. Pure reads over the store and the repository, no clock.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from emendrix.core import ActId, alinea_set
from emendrix.output.json_out import slug
from emendrix.output.repo import OutputRepo
from emendrix.output.repo_git import commit_paths
from emendrix.texts.model import UnreadableVersion
from emendrix.texts.store import TextStore

__all__ = [
    "LABELS_DIR",
    "LABELS_SCHEMA",
    "ActLabels",
    "LabelFile",
    "LabelFiles",
    "LabelsSummary",
    "NotARepository",
    "build_label_file",
    "kept_for",
    "label_acts",
    "labels_path",
    "open_repository",
    "read_label_files",
    "render",
    "write_label_file",
]

LABELS_DIR: Final = "labels"
LABELS_SCHEMA: Final = "1.0"


class NotARepository(ValueError):
    """The output path holds no git repository yet, and this command never creates one."""


class LabelFile(BaseModel):
    """`labels/<corpus>-<key>.json`: each stored version's alinea set, by version."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    label_schema: Literal["1.0"] = Field(
        default=LABELS_SCHEMA, alias="schema", description="The layout this file uses."
    )
    corpus: str = Field(description="The adapter namespace the act belongs to.")
    key: str = Field(description="The act's opaque key within its corpus.")
    versions: dict[str, tuple[str, ...]] = Field(
        description="Each readable stored version's alinea set as sorted canonical parent "
        "prefixes. Empty means known and empty; a version not listed is unknown."
    )


class LabelFiles(BaseModel):
    """Every committed label file, by `corpus/key`, and the paths that did not validate."""

    model_config = ConfigDict(frozen=True)

    files: dict[str, LabelFile] = Field(default_factory=dict, description="By `corpus/key`.")
    unreadable: tuple[str, ...] = Field(
        default=(), description="Repository-relative paths of label files that did not validate."
    )


Outcome = Literal["written", "unchanged", "would_write", "nothing_stored"]


class ActLabels(BaseModel):
    """What `emendrix texts labels` did for one act."""

    model_config = ConfigDict(frozen=True)

    act: str = Field(description="The act's key.")
    outcome: Outcome = Field(description="An act with no readable stored version writes nothing.")
    path: str = Field(description="The file's path relative to the repository root.")
    revision: str = Field(default="", description="The commit made, if one was.")
    versions: int = Field(default=0, description="Stored versions read into the file.")
    unreadable: int = Field(default=0, description="Stored versions that would not read.")
    with_alineas: int = Field(default=0, description="Versions whose alinea set is not empty.")


class LabelsSummary(BaseModel):
    """One run of `emendrix texts labels`."""

    model_config = ConfigDict(frozen=True)

    dry_run: bool
    acts: tuple[ActLabels, ...] = ()


def labels_path(act: ActId) -> str:
    """`labels/eu-32024R1689.json`, relative to the repository root, with the twins slug."""
    return f"{LABELS_DIR}/{slug(act.corpus)}-{slug(act.key)}.json"


def render(document: LabelFile) -> str:
    """The committed text: sorted keys, two-space indent, one trailing newline."""
    data = document.model_dump(mode="json", by_alias=True)
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_label_file(store: TextStore, act: ActId) -> tuple[LabelFile, int]:
    """The act's label file from every stored version, and how many versions would not read."""
    versions: dict[str, tuple[str, ...]] = {}
    unreadable = 0
    for name in store.versions(act.corpus, act.key):
        stored = store.read(act.corpus, act.key, name)
        if stored is None or isinstance(stored, UnreadableVersion):
            unreadable += 1
            continue
        pairs = ((node.location, node.parent) for node in stored.nodes)
        versions[stored.header.version] = tuple(sorted(alinea_set(pairs)))
    document = LabelFile(corpus=act.corpus, key=act.key, versions=versions)
    return document, unreadable


def open_repository(path: Path) -> OutputRepo:
    """The changelog repository at `path`, refused unless emendrix already created it there."""
    repo = OutputRepo.open(path)
    if not (repo.path / ".git").exists():
        raise NotARepository(
            f"{repo.path} is not a git repository yet; the changelog repository is created by "
            "the loop's first write, and a label file is committed only into an existing one."
        )
    return repo


def write_label_file(
    repo: OutputRepo, document: LabelFile, *, dry_run: bool = False
) -> tuple[str, str | None, bool]:
    """Place the file and commit just that path: `(path, revision, unchanged)`.

    Identical bytes write and commit nothing. With `dry_run` nothing is written and `unchanged`
    still says whether a write would move the file.
    """
    relative = labels_path(ActId(corpus=document.corpus, key=document.key))
    target = repo.path / relative
    text = render(document)
    current = target.is_file() and target.read_text(encoding="utf-8") == text
    if current or dry_run:
        return relative, None, current
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    subject = (
        f"labels: {document.corpus}/{document.key} alinea sets for {len(document.versions)} "
        "versions"
    )
    revision = commit_paths(repo.path, [relative], subject, initialised=False)
    return relative, revision or None, not revision


def label_acts(
    store: TextStore, repo: OutputRepo, acts: Iterable[ActId], *, dry_run: bool
) -> LabelsSummary:
    """Build, and unless `dry_run` commit, the label file of each act in turn."""
    done: list[ActLabels] = []
    for act in acts:
        document, unreadable = build_label_file(store, act)
        outcome: Outcome = "nothing_stored"
        path, revision = labels_path(act), None
        if document.versions:
            path, revision, unchanged = write_label_file(repo, document, dry_run=dry_run)
            outcome = "unchanged" if unchanged else "would_write" if dry_run else "written"
        done.append(
            ActLabels(
                act=act.key,
                outcome=outcome,
                path=path,
                revision=revision or "",
                versions=len(document.versions),
                unreadable=unreadable,
                with_alineas=sum(1 for kept in document.versions.values() if kept),
            )
        )
    return LabelsSummary(dry_run=dry_run, acts=tuple(done))


def read_label_files(repo_path: Path) -> LabelFiles:
    """Every `labels/*.json` of the repository, read and validated; a bad file is named."""
    files: dict[str, LabelFile] = {}
    unreadable: list[str] = []
    for path in sorted((repo_path / LABELS_DIR).glob("*.json")):
        relative = path.relative_to(repo_path).as_posix()
        try:
            document = LabelFile.model_validate_json(path.read_bytes())
        except (OSError, ValidationError):
            unreadable.append(relative)
            continue
        files[f"{document.corpus}/{document.key}"] = document
    return LabelFiles(files=files, unreadable=tuple(unreadable))


def kept_for(files: LabelFiles, act: ActId, version: str) -> frozenset[str] | None:
    """The version's alinea set, or `None` for an act or version the files do not know."""
    document = files.files.get(f"{act.corpus}/{act.key}")
    if document is None:
        return None
    listed = document.versions.get(version)
    return None if listed is None else frozenset(listed)
