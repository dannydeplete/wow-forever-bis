# Canonical data model

The site now publishes a normalized data file at `data/model.json` (on GitHub Pages: `/data/model.json`).

## Migration strategy

- `data/current.json` remains the validated source-list payload and continues to support the existing frontend.
- `data/bis-items.json` remains the compact metadata payload for the current BiS item picker.
- `data/class-spec-catalog.json` defines all nine classes and the curated specialization roster independently from current BiS coverage.
- `data/model.json` is generated during the deployment build from those inputs. It is the canonical, normalized foundation for the next frontend and data-source integrations.
- The model is generated atomically. A failed build does not replace the previous source data.

## Main collections

| Collection | Purpose |
| --- | --- |
| `factions` | Shared faction definitions. Items are not duplicated by faction. |
| `classes` | Class identifiers and display names. |
| `specs` | Specializations, their class relation, role, simulator support and BiS coverage status. |
| `slots` | Canonical equipment slots and display order. |
| `profiles` | A faction + class + specialization + phase combination. |
| `items` | Deduplicated shared item records. |
| `bisEntries` | Ranked item references for a profile and equipment slot. |
| `simPresets` | Imported community simulator gear presets; never treated as measured results. |
| `simulationResults` | Reserved collection for measured, fully configured simulator runs. Empty until real runs are stored. |
| `sources` | Registry of BiS, item metadata and simulation data sources. |

## Class and specialization catalog

The catalog contains 9 classes and 31 source-listed class/build entries: 28 talent-tree specializations plus the Frostfire Mage, Melee Hunter and Shockadin Paladin build variants. The simulator mapping is curated from the WoWSims Forever module tree at commit `98b4a38efcd3cfe77dc5c8004c21ad26121eb413`; the BiS page mapping is curated from Zockify's published build selectors.

A simulator module is not always one-to-one with a talent-tree specialization. For example, the Hunter module contains Beast Mastery, Marksmanship and Survival builds plus the SV Melee build; the Mage module contains Arcane, Fire, Frost and Frostfire builds; the Rogue module contains Assassination, Combat and Subtlety builds. The catalog therefore stores the stable specialization/build ID, parent talent-tree where applicable, upstream simulator module/proto spec and the source-specific Zockify class/spec slug and exact page heading. Melee Hunter is mapped to the SV Melee simulator build; Shockadin is mapped to the Holy Shock build in the Retribution Paladin module.

Each spec has independent status fields:

- `simulator.status`: `simulated` or `gear-planner-only`. Restoration Druid is explicitly marked gear-planner-only because the upstream module says healing spells are not implemented.
- `simulator.presetImportStatus`: whether this project has imported gear preset records for that spec. The simulator module can exist even when this project has not yet imported its presets.
- `bisCoverage.status`: `seed-data-present` when the current BiS seed contains entries, otherwise `not-yet-imported`. The current seed still covers only the original 10 ranged-caster specs and Horde.

A catalog entry is not a claim that the spec has a complete or validated BiS list. Missing BiS coverage must remain visible as missing data, not be filled with inferred gear.

## Stable identifiers

- Items use `item:<numeric-id>` when a numeric game item ID is available.
- Items without a numeric ID use `item-name:<sha256-prefix>`, based on the normalized name.
- Profiles use `<faction-id>:<class-id>:<spec-id>`.
- BiS entries reference items via `itemId`; they do not copy the full item record into each profile.

## Provenance

Each BiS entry records its source ID, source URL and source update date when exposed by the source.

Each item stores a `fieldSources` map so later source-priority rules can tell where individual values came from (for example, item quality, item level, icon and Wowhead link). The nested `tooltip` record contains the Knowledge Base item stats and loot-source rows used by the WoW-style hover and comparison tooltips. A missing or unverified value is kept empty rather than being presented as authoritative.

The initial source registry includes Zockify, WoW Forever KB and WoWSims. Registry presence does not imply that every source currently supplies BiS rankings. Actual field provenance is recorded per item.

## WoWSims integration

The deployment imports the upstream WoWSims Forever gear presets into `simPresets` and merges their referenced item records into the shared `items` collection. Every preset stores its source path, source URL, spec, grouping, phase/tier, gear slots, item references and resolution counts. Upstream data is pinned to the exact WoWSims commit SHA used during that build.

A preset is classified as `community-simulator-gear-preset` and has `rankingClaim: false`. It is not automatically a BiS ranking and is not evidence that the gear set maximizes DPS. The source files include several different formats (JSON gear arrays and SIML gear/default files), so the importer preserves original tokens/modifiers and unresolved counts.

Where a WoWSims default SIML file embeds a simulation configuration, the import captures its fingerprint and selected context (spec, talents, race, professions, target level, encounter duration, iterations and zone). The upstream configuration remains linked at the pinned source commit.

### Measured simulation results

`simulationResults` is separate and currently empty. A record must represent a completed measured run, not a static preset. Before comparing gear or prioritizing upgrades, each record must preserve at least:

- profile/spec, complete gear item IDs and relevant enchantments;
- talents, rotation/APL and simulator version;
- encounter model, target(s), fight duration and duration variance;
- raid/party/individual buffs and target debuffs;
- consumables, professions, race and other player settings;
- iterations, mean DPS and statistical spread (for example standard deviation or confidence interval);
- generation timestamp and a link/reference to the original report.

Runs are comparable only when their configurations are aligned. A ranking or upgrade delta must therefore be calculated from controlled comparisons or clearly disclose the configuration difference. No static preset is labelled `max-sim-damage` by assumption.

## Current coverage

The class catalog contains 9 classes and 31 build entries. The committed `data/current.json` seed still contains 437 legacy BiS rows for the original 10 ranged-caster builds on Horde, so the first expanded snapshot is not complete until the full source refresh succeeds. The catalog-driven importer now validates and fetches 31 Raid Phase 1 build pages for each faction (62 pages total), retaining the source's top three choices per slot and the role of each build. It writes the output atomically and aborts the refresh if any page fails, so a partial dataset is never published. The model contains 254 upstream WoWSims item records merged into the shared item pool and the latest preset snapshot contains 52 active presets. Two imported ring tokens remain explicitly unresolved: Balance Druid / Phase 1 BiS / finger1 and Shadow Priest / Phase 1 BiS / finger2 (`brilliant_watchers_signet_ilvl65`).

## Versioning

The top-level `schemaVersion` is independent of the website version. Increment it when the structure or semantics of the model change in a way that requires frontend migration.


## Healer gear tracks

Every healer specialization has two independent gear tracks in `specs[].gearTracks`:

- `healing`: curated healing BiS, ranked for healing throughput. This must not be inferred from DPS-oriented gear or from an arbitrary simulator default.
- `damage`: a damage-oriented set, ranked only from a separately validated damage build and measured DPS simulations. A static gear preset alone is not a simulation result.

Each track contains a localized label, intended performance metric, ranking type, source-data status and simulator capability. Track-level BiS counts and imported preset counts are rebuilt from the actual records. A healer preset must explicitly declare its `gearTrackId` and `performanceMetric`; the build fails if they do not agree.

The upstream healer modules were checked individually at the catalog's pinned WoWSims commit:

- Holy Paladin uses `enableHealing: true`; its default gear is explicitly `devOnly` and remains excluded from BiS import.
- Discipline/Holy Priest uses `enableHealing: true`; its Pre-Raid gear is explicitly `devOnly` and remains excluded from BiS import.
- Restoration Shaman's source comments that its rotation measures raw healing; this is not classified as a damage build. No `gear_sets` folder exists for this module at the inspected commit.
- Restoration Druid remains gear-planner-only because healing spells are not implemented upstream.

The expanded Zockify importer supplies a curated Healing BiS list for healer builds and writes those entries to the `healing` track. No healer damage set or damage ranking is inferred from healing gear; the `damage` track remains empty until a damage-capable build and measured simulation results are verified.

## Localization foundation

The model declares German (`de-DE`) as the enabled default locale and English (`en-US`) as a planned locale. Curated labels such as the two healer gear tracks already have locale-keyed values. The visible language switcher is not yet enabled. The current page remains German while the locale dictionary is expanded to cover static and dynamically rendered labels. When the switcher is added, translations will use a German fallback. Canonical item, boss, encounter and source names will be preserved rather than machine-translated.

## Validation

The deployment runs `scripts/validate_data_model.py` after generation. It checks unique IDs, class/spec/profile/item references, role-to-gear-track compatibility, healer-specific track semantics, preset metric consistency, duplicate equipment slots, item resolution counts and track-level coverage counters. Known unresolved upstream item tokens are allowed but must remain explicitly unresolved.


## Item tooltip data

The deployment first uses an exact Knowledge Base match where item ID/name can be confirmed, then falls back to the pinned WoWSims Forever item database and its companion `assets/database/tooltips.json` for newer items or missing tooltip fields. WoWSims matching uses numeric IDs from imported presets where available, otherwise a unique exact name; ambiguous names are never guessed. The tooltip object contains item level, required level, binding, slot, armor/subclass, armor value, weapon damage/speed/DPS, numeric stats, additional stats, equip/use effects, set name, reputation requirements, sell price, description, estimated-data status and detailed acquisition sources. WoWSims static spell descriptions are included only when their text is available as literal source text; dynamic values are not fabricated.

Loot sources are kept as separate records with kind, source/NPC/quest/object ID, name, zone, extra context, drop chance and a Wowhead link. The frontend displays only values actually supplied by the source. In the 27 December 2026 Knowledge-Base-only build, 163 of 322 canonical items had detailed tooltips and 254 loot-source records; the WoWSims tooltip fallback is now part of the build pipeline and its new coverage is logged separately. Missing durability or unprovided stat fields are not synthesized. The data validator checks tooltip structure, stat maps, effects, source records, drop chance ranges and source-link formats.


## Item stat display rules

Hit, critical strike, haste, expertise, dodge, parry and block ratings are displayed as percentages using the exact rating-per-percent constants from the imported WoWSims Forever revision (`ui/sim/constants/mechanics.ts`). The build reads these constants at the same pinned upstream commit as the item database and stores them in `itemStatDisplayRules.ratingPerPercent`. If the preset import fails because GitHub raw-content is temporarily unavailable, the build uses the last verified immutable WoWSims revision (`98b4a38efcd3cfe77dc5c8004c21ad26121eb413`). Network requests retry transient failures. If the mechanics source itself remains unavailable, the build uses the last verified Forever values (Hit 10, Crit 14, Haste 10, Expertise 10, Dodge 12, Parry 15, Block 5) and marks the source mode as a fallback. Tooltip and comparison views share these same rules.

Spell damage and healing power are displayed like the game tooltip: equal amounts are combined into one line; differing amounts remain separate. The side-by-side comparison keeps Spell Damage and Healing Power as separate rows so the difference remains clear.


## BiS faction restrictions

A specialization may optionally define `factionRestriction` as `horde` or `alliance` in `data/class-spec-catalog.json`, but only when the upstream BiS guide explicitly marks that specialization as exclusive to that faction. When omitted, the character-sheet comparison defaults to the combined `Horde & Allianz` view. The generated `bisCoverage.factions` field reports which factions currently have imported rows; it is coverage metadata, not a faction restriction.
