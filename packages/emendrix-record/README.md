# emendrix-record

The published emendrix record as a reader sees it: the models of the files the pipeline
publishes, a safe reader that reads them fresh on every call, and pure helpers over the
record's keys, locations, references and rows. Every reader beside the pipeline reads the record through it, the MCP server in
`../emendrix-mcp` included, so there is one reader and one contract test against the writer.

> Not legal advice: this output is machine-computed from published texts, carries no lawyer's
> review, and is engineering assistance only.

## What it reads

Two locations it is given, both read-only, both read again on every call:

- the directory of a changelogs repository: `index.json` at the root, `<corpus>/<act>/index.json`
  per act, the payloads under `<corpus>/<act>/changes/`, and `<corpus>/<act>/register.json` for
  an act whose substance tables are read as entries, every path taken from the index and
  resolved under the root (one that leaves it is refused);
- optionally, the `api/v1/catalogue.json` a site build wrote, for labels, aliases, domains and
  page addresses, and the substance files the same build wrote beside it: `substances.json`, every
  CAS and EC number an entry in the record prints, and `substances/<scheme>-<value>.json`, one
  number's entries and changes; and `amending.json`, every amending act a committed change names,
  with its official number, title, label, EUR-Lex address and page. Without the catalogue every
  permalink, every substance read and every amending-act name is reported unavailable.

Three further readers take a directory or a file each, read on every call:

- `twins.py` reads the twin maps under the changelogs repository's `twins/`, one JSON document
  per pair of acts, and `twin_of` answers the twins of one unit from either side of every map,
  with the published ratio, the `identical` and `numbering_only` flags, the passages and the
  map's method. "Twin" means textually similar and nothing more. A unit no map names and a unit a
  map leaves unpaired are two different `Unavailable` reasons.
- `texts.py` reads the text store `emendrix texts build` keeps beside the changelogs:
  `TextShelf` lists acts and stored versions, reads one version file whole with every check the
  pipeline's decoder makes (gzip, the header's version, the node and unit counts, every digest),
  gives the units the version's source marks as deleted (`deleted` on the header, null when the
  file predates the list and so does not say), and reads `states.json` and `versions.json` (each
  version's date and document address, each unit's citation anchor). The store is published to members but not to the public web: a
  member may serve one provision per call from it and never the store whole. A directory without
  the store's marker file, a missing or damaged file and a missing `versions.json` are each an
  `Unavailable` with its reason.
- `alineas.py` reads one alinea-set file the changelogs repository publishes as
  `labels/<corpus>-<key>.json`, the coordinates of the parents that hold points under more than
  one alinea in each version; for a missing or invalid file, or a version it does not list,
  `kept_for` gives `None`, and a label is then printed at every level.

A payload whose bytes differ from the `sha256` its index row states is still returned, marked
as a mismatch: it means the repository is being rewritten while it is read. Every failure is a
value, `Unavailable`, with a sentence a caller can repeat, never an exception.

## What it never does

It depends on `pydantic` only and never on `emendrix`, so nothing that reads through it can
reach the pipeline's model stage. It calls no model, opens no connection, reads no clock and no
environment, and writes no file. It decides nothing: every field is read off a published file,
and the helpers in `links.py`, `locations.py`, `identifiers.py`, `versions.py`, `alineas.py`,
`certainty.py`, `matching.py`, `ordering.py` and `references.py` are mechanical rules written
down in their docstrings. A substance file says where a number appears in the record and nothing
about what the law makes of a substance: a number no file names is printed by no entry the record
holds, and many entries name a group of substances and print no number.

## Layout

| Module | Holds |
|---|---|
| `emendrix_record/__init__.py` | `DISCLAIMER`, the same sentence as the pipeline's |
| `emendrix_record/models.py` | the root index, an act index, an act's register and the catalogue |
| `emendrix_record/payload.py` | one payload: the event, its changes, their table entries, its corroboration |
| `emendrix_record/substances.py` | the site build's substance files: the list of numbers and one number's file |
| `emendrix_record/reasons.py` | `REASON_SENTENCES`, one sentence per `dispute_reason` code |
| `emendrix_record/reads.py` | what a read returns: `PayloadRead`, `ChangeRead`, `SubstanceRead`, `Unavailable` |
| `emendrix_record/site_files.py` | `SiteFiles`, which reads the catalogue and the substance files beside it |
| `emendrix_record/record.py` | `Record`, which reads the repository's files off disk on top of `SiteFiles`, and `row_for` |
| `emendrix_record/links.py` | `change_anchor` and `entry_anchors`: the fragment the site gives one change |
| `emendrix_record/locations.py` | `within`, `parse_location` and `human` over canonical locations |
| `emendrix_record/twins.py` | `twin_maps` and `twin_of` over the published twin maps |
| `emendrix_record/texts.py` | `TextShelf`, the text store's reader, and `slug`, its path-segment rule |
| `emendrix_record/versions.py` | `version_date`: the consolidation date a version id carries in its trailing `-YYYYMMDD`, never an application date |
| `emendrix_record/amending.py` | `AmendingFile`: the site build's list of amending acts, each with its number, title, label, EUR-Lex address and page |
| `emendrix_record/alineas.py` | `alinea_set`, `read_label_file` and `kept_for`: where a version holds points under more than one alinea, which decides the label a location is printed with |
| `emendrix_record/certainty.py` | `level`, `say` and `in_force_note`: a stored row's certainty level (`textless`, `disputed`, `single_source` or `agreed`), a label over its stored statuses and never a probability, and the fixed sentence each level but `agreed` carries |
| `emendrix_record/matching.py` | `location_rule`: whether a change matches a watched provision, and by which rule (`at`, `inside`, `container`), by containment over locations |
| `emendrix_record/ordering.py` | `natural_key` and `location_key`: document order for enumerators and canonical locations |
| `emendrix_record/references.py` | reading a typed reference (`MDR 10(9)`, `Article 10`, `AR 10 PA 2`) into an act and a location by string rules, with what was left unread |
| `emendrix_record/identifiers.py` | `parse_identifier`: a typed CAS, EC or CLP Index number, with or without hyphens, by its check digit |

Three tests in the `emendrix` suite import both distributions:
`tests/output/test_record_contract.py` holds the models, the disclaimer, the dispute-reason
sentences, the anchor rule and the identifier readings to the originals,
`tests/output/test_record_texts.py` holds the text store and twin map readers to a store and a
map the pipeline wrote, and `tests/output/test_record_fixture.py` holds the committed fixture
under `tests/fixtures/` to what the emendrix writers produce. The member's own
`tests/test_record_architecture.py` checks over the source that it keeps the promises above.
