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

The catalogue covers 9 classes and 35 published Raid Phase 1 BiS builds. The source separates build variants such as Feral DPS/Tank, Survival Melee/Weave, Arcane Fire, Combat Daggers and the two Demonology Brand builds. The importer reads one source page per build and produces both faction profiles; Horde-specific rows override only the slots the source marks as different. The committed fallback snapshot remains the original 437 Horde rows for 10 ranged-caster specs until the first full refresh succeeds. It is retained without its old source URLs and is never represented as complete coverage.

The replacement source is **WoW Forever BiS List** (https://wowforeverbislist.com/raidp1/). It builds gear recommendations from estimated stat weights and estimated proc/effect values; the site states that these are not fully validated in-game. Our data model labels the ranking method accordingly. The lists also include only items currently discovered in WoW Forever. Source pages are updated with game builds.

WoWSims support is recorded separately from imported BiS. The latest preset snapshot contains **52 active gear presets** and **254 upstream item records**. Static simulator presets remain separate from measured simulation results and curated gear recommendations.

## Sources and attribution

- WoW Forever BiS List: https://wowforeverbislist.com/raidp1/ (Raid P1 gear recommendations; estimated stat weights and effects)
- WoW Forever Knowledge Base: https://github.com/gBlaku/wow-forever-kb (item metadata and tooltips)
- WoWSims Forever: https://github.com/wowsims/forever (MIT; simulator data and presets)

## Build and deployment

GitHub Actions validates the Python data builders, refreshes/imports source snapshots where possible, builds the normalized model, and deploys the static site to GitHub Pages. If an external source fails, the workflow keeps the last known-good BiS snapshot rather than publishing partial data. A deliberate full class/spec source refresh can be triggered by a merge commit containing the marker `[refresh-bis]`; scheduled and manually dispatched refreshes remain supported as well.

See [DATA_MODEL.md](DATA_MODEL.md) for the schema, source provenance and current data limitations.


## Healer gear tracks and language support

Healer data from WoW Forever BiS List is assigned to the **Healing BiS** track. It is based on the source's estimated stat weights, not a fully validated in-game healing simulation. The separate **Damage Set** track remains distinct and requires a damage-capable build and measured DPS results; healing gear is never relabelled as DPS gear.

German is the current interface locale. The healer-track labels already carry German and English values; English is planned but is not yet enabled for the full interface. A visible language switcher will follow once all static and dynamically rendered interface strings are covered and tested. Original item and source names remain canonical.

## Public WoW Forever Armory import

The **Charakterbogen** view can import any publicly visible Forever character by Armory URL or by character name + region (EU, US, KR, TW). Forever characters do not use realms. Profiles are cached locally in the browser's IndexedDB (maximum 20) and can be refreshed on demand.

The static GitHub Pages site cannot securely fetch the Armory HTML directly because the upstream page is not a browser CORS API. The repository therefore includes a small Cloudflare Worker in `worker/wow-forever-armory.mjs`, which reads the public Armory page server-side and returns only the character fields needed by the sheet. No Battle.net login or Blizzard API credentials are required for public profiles. The upstream embedded page format is unofficial and may change.

### One-time Worker setup

1. Create or sign in to a Cloudflare account and enable the account's `workers.dev` subdomain.
2. In Cloudflare, create an API token with **Workers Scripts: Edit** permission for the account.
3. In the GitHub repository, open **Settings → Secrets and variables → Actions** and add:
   - `CLOUDFLARE_API_TOKEN` (the token)
   - `CLOUDFLARE_ACCOUNT_ID` (the Cloudflare account ID)
4. Run **Actions → Deploy WoW Forever Armory API → Run workflow**.
5. Copy the deployed URL shown by Wrangler. It follows the form `https://wow-forever-armory.<your-workers-subdomain>.workers.dev`.
6. Open the **Charakterbogen** tab on the website, paste this URL into **Armory-Dienst**, and save it once in the browser.

The Worker exposes:
- `/health` – health and supported region list
- `/search?region=eu&q=Character%20Name` – public character search
- `/profile?region=eu&slug=forename-surname` – full public character profile

The frontend fetches a profile only when it is first imported or when the user explicitly clicks Refresh. Saved profiles remain in IndexedDB and do not need another Armory request on every visit. This cache is scoped to the guest or signed-in account on each browser/device. Signed-in users can synchronize cached character profiles and personal settings via account snapshots. Automatic Battle.net character sync remains future work.


## Accounts and personal data

The website supports guest mode and Supabase email accounts. Signed-in personal settings and cached characters are isolated by account and can be synchronized using versioned snapshots. After a confirmed sync, the browser stores a revision- and hash-verified common base. On conflicting device versions, choose “Zusammenführung prüfen” to combine independent additions, edits and deletions at record level (BiS lists, matrix views, gear profiles and characters) or storage-key level (other settings). Conflicting edits to the same record or setting require an explicit local/cloud choice; both originals are backed up before applying the merged version. Devices without a verified common base cannot use this merge. The cloud update is revision-filtered and local changes are rechecked; a partial local/cloud failure is reported. This is not a field-level or fully atomic cross-device merge.

The account dialog also supports importing old, unscoped browser data. Import into an existing account adds distinct record IDs and missing settings, skips identical records, and stops without replacing data if the same record or setting has a different version. Confirmation and a local backup precede replacement. The original unscoped store is not deleted. Backups can be exported from the account dialog.

Tests: `node --test tests/account-sync.test.mjs` for frontend logic; `tests/account-rls.integration.sql` is a rollback-only database integration test for an administrator in an appropriate test environment. It creates synthetic SQL fixtures, not real login sessions. See [ROADMAP.md](ROADMAP.md), [PROGRESS.md](PROGRESS.md) and the [public project status](https://dannydeplete.github.io/wow-forever-bis/status/).


### Personal profile and main/alt characters

In the account dialog, an optional private display name and one imported character can be selected as the main. The character list also has a star toggle. When a saved main exists, other imported characters are labeled as alts, the main is listed first and preferred on page startup. No character is promoted automatically if the main is absent. Profile data is stored in the account-scoped snapshot; the setting is not a public profile or an authorization field. After this release, reload older open tabs before syncing because older clients do not recognize the new profile setting.


### Reviewed item correction release preview

An owner may copy an approved proposal export from the Data Quality Center. The export is not proof of authorization: a trusted Git operator must compare the exact proposal ID, status and values against the live owner list, verify the source, and keep private information out of source/reason (published as item metadata). Combine exports by concatenating their `proposals` arrays in a single version-1 manifest.

Use a freshly generated, **uncorrected** enriched catalog (same inputs and generation steps as refresh-and-deploy; do not use already corrected public data):

```sh
python scripts/apply_item_corrections.py --items data/bis-items.json --preview /tmp/approved.json
python scripts/apply_item_corrections.py --items data/bis-items.json --preview /tmp/approved.json --candidate /tmp/item-corrections.candidate.json
```

The preview shows old/new values and the complete v2 registry candidate. It never writes over the catalog or registry and refuses an existing candidate path. Review the diff, run the normal correction and normalized-model build/validation in an isolated checkout with the candidate registry, then commit the reviewed registry only after successful validation. GitHub Actions rechecks every field against a fresh uncorrected source catalog before deployment. An upstream change, missing/duplicate target ID, changed name, already registered field, reused proposal ID, or unsupported value blocks the release. Existing corrections are not automatically replaced or removed. An empty v1 registry can be converted; nonempty v1 requires explicit migration. The existing registry was empty at migration.

The owner approval and successful deployment are separate states. The exported JSON is not authenticated by the build; the trusted Git operator remains responsible for confirming the approved record. Automatic publication history, proposal replacement and deployment reconciliation are future work. No tokens or additional services are required.


### Full isolated model release preview

After generating the same **uncorrected** enriched catalog and icon mappings used by the Pages pipeline, run:

```sh
python scripts/preview_item_release.py --manifest /tmp/approved.json --report /tmp/item-release-review.json
```

The existing and candidate registries are applied to the same frozen input snapshot, then the actual model builder and validator run for both. The preview rejects changes to unrelated items, BiS entries, profiles, presets or other model fields (except the generated timestamp); within a corrected item only the approved tooltip field, corresponding catalog slot/item level and review provenance may differ. The report includes input SHA-256 hashes, changes and candidate registry, and cannot overwrite an existing report. Keep it private until checked for sensitive source/reason text. The candidate itself is not installed or published. The report is not a signed approval or a guarantee about later upstream snapshots.

CI runs `python scripts/preview_item_release.py --smoke` using an in-memory synthetic correction against a suitable real-catalog item; it cannot write a report, never changes the real registry, and the temporary files are removed before the normal build. The smoke check intentionally fails if no suitable uncorrected item exists. Release history and rollback reconciliation are still future work.


### Registry history and withdrawal

From now on, use the history-aware preview for releases; commit both `data/item-corrections.json` and `data/item-correction-history.json` together after verifying the live Owner approval and reviewing the isolated model report:

```sh
python scripts/item_correction_history.py --manifest /tmp/approved.json --report /tmp/release.json
python scripts/item_correction_history.py --withdraw 123 --reason "Verified source restored" --report /tmp/withdrawal.json
```

The withdrawal example uses a placeholder proposal ID: select the exact active proposal and confirm the reason with the authorized operator. Both commands return the candidate registry and append-only history in the report without overwriting existing files. Withdrawals preserve other fields and restore the freshly generated source value, but deliberately require a valid existing baseline; source drift needs separate recovery. Do not copy previous registry versions alone: existing history cannot be rewritten and proposal IDs cannot be reused.

CI checks the ledger replay and the previous Git prefix on pushes. After model validation, it packages a public release receipt at `data/item-correction-publication.json` with run/attempt/commit and minimal correction events. The admin list matches this receipt to the DB proposal and labels current delivered active/withdrawn state independently of review status. Reading the live receipt establishes current delivered state; historical events are Git release intent, not proof that every intermediate commit deployed. No DB publication status is changed by the browser or CI; the server-side approval retirement is described below; per-deployment reconciliation remains open. The repository and build outputs are public: do not put credentials, account IDs, or private information in correction reasons or sources.


### Retiring an approval and creating a replacement

The owner can permanently retire an approved proposal in the Data Quality Center with a reason and explicit confirmation. The original reviewer and decision remain recorded. Active field uniqueness is released, so a staff member may submit another proposal with a new ID and a fresh observed value. It must be reviewed independently. Older clients no longer list retired records as actionable; reload to see the new retirement filter.

Retiring permission in Supabase does **not** remove an active correction from the Pages registry, cancel a build, or prove that a withdrawal was deployed. The independent public receipt can still show the old correction as active. Use the separate history-aware withdrawal preview and release procedure when applicable. The trusted Git operator must recheck the live Owner list and never publish an export from a retired proposal. A copied export is not a revocable credential; automated server-to-deployment reconciliation and source-drift recovery remain future work.

The new RPCs are `list_item_corrections_v2` and `retire_item_correction`; the original list RPC hides retired records and remains shape-compatible. SQL regression tests in `tests/item-correction-proposals.integration.sql` use rollback-only synthetic fixtures.


### Successful deployment archive and explicit stale-source withdrawal

The [deployment archive](data/item-correction-deployments.json) records only individual successful Pages deploy steps on main, with the run/attempt, built commit, workflow head, exact public receipt SHA-256 and active proposal IDs. A Git event may occur without ever being deployed; only a recorded active ID represents that snapshot. The workflow records after deployment with a normal Git fast-forward push from an isolated worktree. A canceled run or concurrent archive push can leave a gap; check the successful deployment step and exact receipt before reconciling, never infer missing history or overwrite prior records. No extra storage service, credentials or separate paid resource required.

To withdraw a registry correction whose source value has changed since review, confirm the exact current **raw** source value and proposal ID, for example:

```sh
python scripts/item_correction_history.py --withdraw 123 --recover-current 20 --reason "Verified updated source" --report /tmp/recovery.json
```

For a slot string, use a JSON string (e.g. `--recover-current '"Chest"'`). The report is an isolated hypothetical before/real source after comparison, not a reconstruction of a past deployed model. It rejects missing/ambiguous item IDs, changed names, invalid source values, unexpected model changes or any other stale active correction. Commit the reviewed candidate and history together. The explicit recovered source value is rechecked in CI until a successful archive record includes the event; after that normal future source updates are allowed. A missing or renamed item requires separate manual recovery. Database approval retirement and deployed state remain separate.


### Central icon review

The icon registry is last-known-good: CDN outages and missing files no longer automatically replace existing mappings. The published `data/icon-coverage.json` version 2 distinguishes verified, missing ID/icon, identity conflicts, conflicting candidates, broken files and unavailable checks. The staff panel can filter and search this public non-personal report. Verification proves that the fixed CDN URL serves an image, not that the artwork is correct.

A trusted Git operator may review a correction in `data/item-icon-overrides.json` (`{"version":1,"items":{}}` initially). Each key is the exact current numeric item ID; the entry has `name`, `expected` (current base registry icon basename or null if absent), `icon` (new lowercase basename), `source` and `reason`. Use existing source evidence and visually verify the artwork; do not guess. Run `python scripts/build_item_icons.py --overrides /tmp/override-candidate.json --preview` on freshly built shared metadata to validate without writing. Then commit the reviewed manifest; normal CI verifies it again and applies it to the uniquely identified normalized model item. An override must have a unique top-level item ID and name, exist in the normalized model, and pass live CDN verification; if not, deployment stops. The underlying registry stays unchanged, and removing the override restores the original mapping (or permits normal discovery if no mapping existed). Git history preserves changes; this is not a browser-side approval or write API. No new external service required.


### Build-scoped source health

The Pages build publishes `data/source-health.json` with the actual selected source URLs and attempted fallback endpoints, source availability, BiS/preset refresh outcomes and snapshot metadata, tooltip coverage, icon status counts and icon API outcomes. A retained snapshot means existing data was used, not that the source was freshly checked. A successful response proves structural availability, not complete or correct item data. The report is public, contains no account data, and the staff view is read-only.

Shared metadata includes per-item `iconEvidence` with the canonical ID, the selected Knowledge Base/WoWSims IDs and all observed BiS/preset IDs for that name. Conflicting identities block automatic icon persistence and lookup; an existing matching registry mapping can be retained without being newly verified. The icon report records individual lookup outcomes, including rate-limit deferrals and explicit response ID mismatches. Other tooltip fields still follow the existing source policy and require separate review. No new network service or paid resource is used by this report.


### Owner icon draft and conflict-free candidate merge

The owner can select an eligible item from the published icon report, preview a replacement CDN basename, confirm the actual artwork and enter public source/reason text. The export is a **single-item draft**, not approval or a live write. A fresh report check rejects changed baselines and active overrides. The existing public data does not require privileged server access; the role check is a UI guard, not a server authorization grant. Never put private information in a Git-bound draft.

Save the draft as a separate JSON file, then on freshly built shared metadata run:

```sh
python scripts/prepare_icon_override.py --draft /tmp/icon-draft.json --output /tmp/icon-candidate.json
```

The candidate must not exist; duplicate keys and replacement of active overrides are rejected. The complete candidate is validated with the normal resolver (identity, expected base mapping, CDN reachability). The command writes only the separate file. Review the diff and run the normalized model build/validation on isolated inputs, then commit the reviewed complete manifest to `data/item-icon-overrides.json`; CI rechecks the live baseline and model. No browser write privilege or automatic activation. Existing overrides require a separately reviewed withdrawal before replacement.


### Numeric icon resolution

Numeric Warcraft DB icon values are checked against the [wowdev verified listfile release](https://github.com/wowdev/wow-listfile/releases/tag/202612291935). The build downloads it only on demand and validates size and SHA-256 before parsing. Only unique Interface/Icons BLP basenames are used. Three distinct matching WoWSims controls must confirm the API convention. Missing evidence, unavailable files and mismatches leave cases unresolved. New mappings carry the source revision and file ID. Existing registry entries remain authoritative. Review the release digest and size in scripts/icon_file_ids.py when updating the source.
