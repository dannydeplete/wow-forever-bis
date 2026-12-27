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

The catalog contains 9 classes and 31 source-listed class/build entries: 28 talent-tree specializations plus the Frostfire Mage, Melee Hunter and Shockadin Paladin build variants. The Zockify importer is now catalog-driven and targets all 31 Raid Phase 1 builds for both Horde and Alliance (62 source pages). The committed legacy seed is still the original 10 ranged-caster specs for Horde until the first complete source refresh succeeds. Missing coverage remains explicit; no gear is inferred.

WoWSims support is recorded separately from imported presets and BiS coverage. The latest preset snapshot contains **52 active gear presets** and **254 upstream item records**. The shared model previously contained **322 items** and **437 legacy BiS entries**; the expanded class catalog now contains **31 build entries**. A simulator module may cover several talent-tree specs, while some source-listed builds are variants of a parent talent tree. Static simulator presets are not presented as simulation-optimized BiS rankings. Two upstream ring tokens remain explicitly unresolved.

## Sources and attribution

- WoW Forever Knowledge Base: https://github.com/gBlaku/wow-forever-kb
- WoWSims Forever: https://github.com/wowsims/forever (MIT; visible attribution is retained in the site)
- Zockify BiS lists: https://www.zockify.com/forever/bis/

## Build and deployment

GitHub Actions validates the Python data builders, refreshes/imports source snapshots where possible, builds the normalized model, and deploys the static site to GitHub Pages. If an external source fails, the workflow keeps the last known-good BiS snapshot rather than publishing partial data. A deliberate full class/spec source refresh can be triggered by a merge commit containing the marker `[refresh-bis]`; scheduled and manually dispatched refreshes remain supported as well.

See [DATA_MODEL.md](DATA_MODEL.md) for the schema, source provenance and current data limitations.


## Healer gear tracks and language support

Healer data is split into **Healing BiS** and a separate **Damage Set** track. Healing BiS requires a curated healing ranking; the damage track requires a verified damage-capable build and measured DPS results. Current upstream healer defaults and testing gear are not silently promoted to BiS.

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

The frontend fetches a profile only when it is first imported or when the user explicitly clicks Refresh. Saved profiles remain in IndexedDB and do not need another Armory request on every visit. This local cache is per browser/device; cross-device sync and automatic Battle.net character sync are future work.
