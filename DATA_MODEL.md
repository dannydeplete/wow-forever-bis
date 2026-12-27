# Canonical data model

The site now publishes a normalized data file at `data/model.json` (on GitHub Pages: `/data/model.json`).

## Migration strategy

- `data/current.json` remains the validated source-list payload and continues to support the existing frontend.
- `data/bis-items.json` remains the compact metadata payload for the current BiS item picker.
- `data/model.json` is generated during the deployment build from those two files. It is the canonical, normalized foundation for the next frontend and data-source integrations.
- The model is generated atomically. A failed build does not replace the previous source data.

## Main collections

| Collection | Purpose |
| --- | --- |
| `factions` | Shared faction definitions. Items are not duplicated by faction. |
| `classes` | Class identifiers and display names. |
| `specs` | Specializations, their class relation and role. |
| `slots` | Canonical equipment slots and display order. |
| `profiles` | A faction + class + specialization + phase combination. |
| `items` | Deduplicated shared item records. |
| `bisEntries` | Ranked item references for a profile and equipment slot. |
| `sources` | Registry of BiS, item metadata and simulation data sources. |

## Stable identifiers

- Items use `item:<numeric-id>` when a numeric game item ID is available.
- Items without a numeric ID use `item-name:<sha256-prefix>`, based on the normalized name.
- Profiles use `<faction-id>:<class-id>:<spec-id>`.
- BiS entries reference items via `itemId`; they do not copy the full item record into each profile.

## Provenance

Each BiS entry records its source ID, source URL and source update date when exposed by the source.

Each item stores a `fieldSources` map so later source-priority rules can tell where individual values came from (for example, item quality, item level, icon and Wowhead link). A missing or unverified value is kept empty rather than being presented as authoritative.

The initial source registry includes Zockify, WoW Forever KB and WoWSims. Registry presence does not imply that every source currently supplies BiS rankings. Actual field provenance is recorded per item.

## Current coverage

The first generated model reflects the coverage in the currently validated source file. It does not imply that all classes, specializations or factions have already been populated. The current Zockify refresh has previously returned HTTP 403 from GitHub Actions; the workflow therefore keeps the last known-good source data rather than deploying a partial scrape.

## Versioning

The top-level `schemaVersion` is independent of the website version. Increment it when the structure or semantics of the model change in a way that requires frontend migration.
