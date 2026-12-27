# WoW Forever BiS

A community gear research and BiS comparison project for WoW Forever.

## Current site

GitHub Pages: https://dannydeplete.github.io/wow-forever-bis/

## Data architecture

- `data/current.json`: last validated BiS list snapshot (currently the original Horde ranged-caster seed).
- `data/bis-items.json`: shared item metadata plus source-backed tooltip stats, effects, sell prices and loot/drop sources.
- `data/class-spec-catalog.json`: full class/specialization catalog, independent of BiS coverage.
- `data/wowsims-presets.json`: imported WoWSims Forever gear presets.
- `data/model.json`: normalized model combining shared items, BiS entries, profiles, simulator presets, class/spec metadata and source provenance.

The Item-Suche, Loot-Matrix and klassische Spec-Ansicht use the validated legacy BiS snapshot. The **Klassen & Gear** view reads `data/model.json` and exposes the full class/spec catalog, track-specific BiS coverage and imported WoWSims presets. Item names open an in-game-style tooltip and a pinned left/right comparison panel; tooltips use Knowledge Base data first and WoWSims fallback data for newer items. Gear preset cards use a cleaner WoWhead-inspired aligned item list.

## Current coverage

The class/spec catalog contains 9 classes and 29 specialization/build entries (28 talent-tree specializations plus the Frostfire Mage build variant). Current BiS seed coverage is still limited to 10 ranged-caster specs and Horde. The data model marks this coverage explicitly; unpopulated specs are not filled with inferred gear.

WoWSims support is recorded separately from imported presets and BiS coverage. The latest validated build imported **52 active gear presets** and **254 upstream item records**, producing a shared model with **322 items**, **437 legacy BiS entries**, **9 classes** and **29 specialization/build entries**. A simulator module may cover several talent-tree specs, while a few upstream modules are testing-only or gear-planner-only. Static simulator presets are not presented as simulation-optimized BiS rankings. Two upstream ring tokens remain explicitly unresolved.

## Sources and attribution

- WoW Forever Knowledge Base: https://github.com/gBlaku/wow-forever-kb
- WoWSims Forever: https://github.com/wowsims/forever (MIT; visible attribution is retained in the site)
- Zockify BiS lists: https://www.zockify.com/forever/bis/

## Build and deployment

GitHub Actions validates the Python data builders, refreshes/imports source snapshots where possible, builds the normalized model, and deploys the static site to GitHub Pages. If an external source fails, the workflow keeps the last known-good BiS snapshot rather than publishing partial data.

See [DATA_MODEL.md](DATA_MODEL.md) for the schema, source provenance and current data limitations.


## Healer gear tracks and language support

Healer data is split into **Healing BiS** and a separate **Damage Set** track. Healing BiS requires a curated healing ranking; the damage track requires a verified damage-capable build and measured DPS results. Current upstream healer defaults and testing gear are not silently promoted to BiS.

German is the current interface locale. The healer-track labels already carry German and English values; English is planned but is not yet enabled for the full interface. A visible language switcher will follow once all static and dynamically rendered interface strings are covered and tested. Original item and source names remain canonical.
