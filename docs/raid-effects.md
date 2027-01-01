# Raidcomp · mögliche Effektquellen

Der Planer nutzt eine Auswahl aus WoWSims Forever, Stand 98b4a38efcd3cfe77dc5c8004c21ad26121eb413. Die [Einstellungen](https://github.com/wowsims/forever/blob/98b4a38efcd3cfe77dc5c8004c21ad26121eb413/ui/features/settings/model/buffs_debuffs_auto_gen.ts) liefern die Zuordnung von Klasse, Bereich und englischer Bezeichnung. Die [Simulatorlogik](https://github.com/wowsims/forever/blob/98b4a38efcd3cfe77dc5c8004c21ad26121eb413/sim/core/buffs/buffs_auto_gen.go) trennt insbesondere Windfury Totem im Raid und Mana Spring Totem in der Gruppe.

## Grenzen

Nur bestätigte Zusagen mit Platz zählen. Effekte sind mögliche Optionen. Ausrüstung, Talentwahl, aktive Auren, Begleiter, Reichweite, konkurrierende Effekte und tatsächliche Spielmechanik sind im Spiel zu prüfen. Die Anzeige erhebt keinen Anspruch auf vollständige Abdeckung. Bei einem Simulatorupdate die Zuordnungen in rcEffects erneut prüfen und die Tests aktualisieren.

| Bereich | Effekt | Klasse |
|---|---|---|
| Raid | Arcane Intellect | mage |
| Raid | Mark of the Wild | druid |
| Raid | Power Word: Fortitude | priest |
| Raid | Shadow Protection | priest |
| Raid | Windfury Totem | shaman |
| Raid | Strength of Earth Totem | shaman |
| Raid | Grace of Air Totem | shaman |
| Raid | Aspect of the Wild | hunter |
| Gruppe | Blood Pact | warlock |
| Gruppe | Devotion Aura | paladin |
| Gruppe | Mana Spring Totem | shaman |
| Gruppe | Concentration Aura | paladin |
| Gruppe | Stoneskin Totem | shaman |
| Debuff | Hunter's Mark | hunter |
| Debuff | Curse of the Elements | warlock |
| Debuff | Faerie Fire | druid |
| Debuff | Expose Armor | rogue |
| Debuff | Sunder Armor | warrior |
| Debuff | Thunder Clap | warrior |
| Debuff | Demoralizing Shout | warrior |
| Debuff | Judgement of Wisdom | paladin |
