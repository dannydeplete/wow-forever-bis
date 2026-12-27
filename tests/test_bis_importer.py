from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import update_bis  # noqa: E402


def row(slot: str, item_id: int, name: str, alternatives: str = "") -> str:
    alt = f", alternatives: {alternatives}" if alternatives else ""
    return (
        f'<li>{slot}: <a href="https://www.wowhead.com/forever/item={item_id}">'
        f"{name}</a> (Drop: Test Boss (Hyjal Summit)){alt}</li>"
    )


def fixture(horde: bool = True) -> str:
    entries = [
        ("Head", 10001, "Roostkeeper's Visage"),
        ("Neck", 10002, "Gorget of Remorse"),
        ("Shoulders", 10003, "Grovekeeper Spaulders"),
        ("Back", 10004, "Cloak of the Verdant Conclave"),
        ("Chest", 10005, "Grovekeeper Armor"),
        ("Wrists", 10006, "Astral Bindings"),
        ("Hands", 10007, "Grovekeeper Gauntlets"),
        ("Waist", 10008, "Cord of Ancient Burden"),
        ("Legs", 10009, "Grovekeeper Leggings"),
        ("Feet", 10010, "Grovekeeper Treads"),
        ("Weapon", 10011, "Halberd of Regret"),
        ("Relic", 10012, "Idol of the Ursine Twins"),
    ]
    lines = []
    for index, (slot, item_id, name) in enumerate(entries):
        extra = ", enchant: Lesser Arcanum" if slot == "Head" else ""
        alternatives = (
            f"{name} Alternative A (Drop: Other Boss A (Hyjal Summit)), "
            f"{name} Alternative B (Drop: Other Boss B (Barrow Deeps))"
        )
        lines.append(
            f'<li>{slot}: <a href="https://www.wowhead.com/forever/item={item_id}">'
            f"{name}</a> (Drop: Test Boss (Hyjal Summit)){extra}, alternatives: {alternatives}</li>"
        )
    lines.extend([
        row("Ring", 10101, "Ring of Protection",
            "Ouroboros Ring (Quest: Blackmaw Reclamation (Blackmaw Hold)), "
            "Warden's Signet of Ferocity (Vendor: The Watchers (Exalted))"),
        row("Ring", 10102, "Nordrassil's Ward",
            "Myrmidon's Signet (World Drop), Band of the Great Bear (Drop: Another Boss (Hyjal Summit))"),
        row("Trinket", 10201, "The Lion Horn of Stormwind",
            "Arena Grand Master (Quest: Arena Grandmaster), Force of Will (Drop: Another Boss (Blackrock Depths))"),
        row("Trinket", 10202, "Ragged John's Neverending Cup",
            "Royal Seal of Eldre'Thalas (Quest: Codex of Defense (Dire Maul)), Mark of Resolution (Quest: Alas, Andorhal (Western Plaguelands))"),
    ])
    horde_block = """
      <h2>Horde version</h2>
      <p>Slots that differ for Horde characters (faction-restricted gear):</p>
      <ul><li>Ring: <a href="https://www.wowhead.com/forever/item=10999">Thrall's Resolve</a> (Quest: The Princess Saved? (Blackrock Depths))</li></ul>
    """ if horde else ""
    return (
        "<html><body><h1>Feral (Tank) Druid Phase 1 BiS List</h1>"
        "<p>Alliance; Horde differences below when there are any.</p>"
        f"<ul>{''.join(lines)}</ul>{horde_block}"
        "<h2>Feral (Tank) Druid talent build (0/41/10)</h2></body></html>"
    )


class BisImporterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = {
            "class_id": "druid", "class_slug": "druid", "class": "Druide",
            "spec_id": "feral-bear-druid", "spec": "Feral (Tank) Druid",
            "role": "tank", "source_path": "druid/feral-tank",
            "heading": "Feral (Tank) Druid",
        }

    def test_catalog_has_all_35_source_builds_and_nine_classes(self):
        specs = update_bis.load_specs(ROOT / "data" / "class-spec-catalog.json")
        self.assertEqual(len(specs), 35)
        self.assertEqual(len({s["class_id"] for s in specs}), 9)
        self.assertEqual(len({s["source_path"] for s in specs}), 35)
        self.assertEqual(update_bis.SOURCE_ID, "wow-forever-bis-list")

    def test_parses_alliance_and_horde_slot_override(self):
        rows, slot_order, source_page, _ = update_bis.parse_page(fixture(), self.spec)
        alliance = [r for r in rows if r["faction"] == "Alliance"]
        horde = [r for r in rows if r["faction"] == "Horde"]
        self.assertGreaterEqual(len(alliance), 35)
        self.assertGreaterEqual(len(horde), 35)
        self.assertIn("Alliance|Feral (Tank) Druid", slot_order)
        self.assertIn("Horde|Feral (Tank) Druid", slot_order)
        self.assertEqual(source_page, "https://wowforeverbislist.com/raidp1/druid/feral-tank/")
        alliance_rings = [r["item"] for r in alliance if r["slot"] == "Finger"]
        horde_rings = [r["item"] for r in horde if r["slot"] == "Finger"]
        self.assertEqual(alliance_rings[:2], ["Ring of Protection", "Nordrassil's Ward"])
        self.assertEqual(horde_rings[:2], ["Thrall's Resolve", "Nordrassil's Ward"])
        head = next(r for r in alliance if r["slot"] == "Kopf" and r["rank"] == 1)
        self.assertEqual(head["item"], "Roostkeeper's Visage")
        self.assertEqual(head["itemId"], "10001")
        self.assertEqual(head["enchant"], "Lesser Arcanum")
        self.assertEqual(head["dropSource"], "Drop: Test Boss (Hyjal Summit)")

    def test_absent_horde_override_reuses_alliance_data(self):
        rows, _, _, _ = update_bis.parse_page(fixture(horde=False), self.spec)
        alliance = [(r["slot"], r["rank"], r["item"]) for r in rows if r["faction"] == "Alliance"]
        horde = [(r["slot"], r["rank"], r["item"]) for r in rows if r["faction"] == "Horde"]
        self.assertEqual(alliance, horde)

    def test_nested_parentheses_and_commas_in_item_names_are_preserved(self):
        html = """
        <html><body><h1>Feral (Tank) Druid Phase 1 BiS List</h1><ul>
        <li>Head: <a href="https://www.wowhead.com/forever/item=12345">Temerabor, Greatsword of Reckoning</a> (Drop: Boss Name (Hyjal Summit)), alternatives: Other Greatsword (Drop: Other Boss (Barrow Deeps))</li>
        <li>Neck: <a href="https://www.wowhead.com/forever/item=12346">Neck Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Shoulders: <a href="https://www.wowhead.com/forever/item=12347">Shoulder Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Back: <a href="https://www.wowhead.com/forever/item=12348">Back Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Chest: <a href="https://www.wowhead.com/forever/item=12349">Chest Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Wrists: <a href="https://www.wowhead.com/forever/item=12350">Wrist Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Hands: <a href="https://www.wowhead.com/forever/item=12351">Hand Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Waist: <a href="https://www.wowhead.com/forever/item=12352">Waist Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Legs: <a href="https://www.wowhead.com/forever/item=12353">Leg Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Feet: <a href="https://www.wowhead.com/forever/item=12354">Feet Item</a> (Drop: Boss (Hyjal Summit))</li>
        <li>Weapon: <a href="https://www.wowhead.com/forever/item=12355">Weapon Item</a> (Drop: Boss (Hyjal Summit))</li>
        </ul><h2>Feral (Tank) Druid talent build</h2></body></html>
        """
        sections = update_bis.parse_gear_sections(
            update_bis.BeautifulSoup(html, "html.parser"), "Feral (Tank) Druid"
        )
        parsed = sections["Alliance"]["Kopf"][0]
        self.assertEqual(parsed["item"], "Temerabor, Greatsword of Reckoning")
        self.assertEqual(parsed["dropSource"], "Drop: Boss Name (Hyjal Summit)")
        self.assertEqual(parsed["alternatives"][0][0], "Other Greatsword")


if __name__ == "__main__":
    unittest.main()
