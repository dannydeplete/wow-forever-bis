# Forever BiS 0.1.0 · Beta

Das [ZIP im Raid Manager](https://dannydeplete.github.io/wow-forever-bis/?view=raidView) liegt unter **Forever BiS · Companion-Addon**. Entpacke den Ordner so, dass `_forever_/Interface/AddOns/ForeverBiS/ForeverBiS.toc` existiert. Starte das Spiel neu. Die erste Version zielt auf Interface 16001. Die Abnahme im Forever-Client steht aus.

## Vom Spiel zur Website

1. Öffne im Spiel `/fbis`. Kopiere den markierten Snapshot mit Strg+C. „Snapshot“ aktualisiert die Daten.
2. Füge ihn im Raid Manager unter „Snapshot aus /fbis“ ein. Wähle **Snapshot prüfen** und bei Bedarf eine gespeicherte BiS-Liste deiner Klasse. Der Vergleich berücksichtigt angelegte Gegenstände, auch vertauschte Ringe und Schmuckstücke. Taschen und Bank bleiben außen vor.
3. Bei einem Raid zeigt die Vorschau die Gruppen. Prüfe die Specs manuell. Ohne ausgewählte Spec wird ein Spieler ausgelassen. In der freien Planung können belegte Plätze oder eine kleinere Kapazität zu einer anderen Platzierung führen. Kontrolliere das Ergebnis und nutze bei Bedarf „Rückgängig“.
4. Zum Leeren der Ansicht **Vorschau leeren** wählen. Bereits übernommene Spieler bleiben in der freien Planung.

## Loot

- `/fbis start` aktiviert die Raid-Aufzeichnung pro Charakter, auch über einen Neustart hinweg. `/fbis stop` pausiert sie. Der Snapshot enthält die jüngsten 100 Raid-Lootmeldungen, auch aus früheren Sitzungen. Er enthält Spielernamen. Bitte den Rohtext vertraulich behandeln.
- Das Addon liest die erste Item-ID einer Lootmeldung. Es versucht, den Empfänger aus deutschen und englischen Meldungen zu erkennen. Der letzte Boss innerhalb von fünf Minuten nach einem Sieg ist ein möglicher Hinweis. Eine Meldung kann auch Handelsware oder anderen Loot betreffen.
- Übernimm nach Prüfung die Item-ID in „Loot prüfen“. Die Vorschau erzeugt keine Raidvergabe und schreibt keine Daten in die Cloud.

## Von der Website ins Spiel

Wähle die persönliche Liste und **BiS-Code anzeigen**. Für Reservierungen nutze den HR/SR-Export des Raids und öffne „Forever BiS · Reservierungen für /fbis“. Die Raidleitung erhält die sichtbaren HR/SR, Teilnehmer erhalten HR und eigene SR. Nur numerische Item-IDs und Markierungen werden übertragen. Namen und Konkurrenzzahlen bleiben draußen.

Kopiere den jeweiligen Code, öffne `/fbis` und ersetze den markierten Text mit Strg+V. **Code anwenden** ersetzt jeweils die BiS- oder die Reservierungsmarkierungen für diesen Charakter. Bei einem Raidwechsel entfernt `/fbis clear` die Reservierungen. Codes aktualisieren sich nicht automatisch.

## Prüfungen

- `lua tests/companion.lua` im Projektverzeichnis simuliert Login, Lootmeldungen und Tooltip-Aufrufe.
- `python scripts/package_companion.py` aktualisiert nach Quelländerungen das eingebettete ZIP. Mit `--check` auf Übereinstimmung prüfen.
- `node --test tests/account-sync.test.mjs` und `python tests/raid_manager_browser.py` prüfen das Website-Format und die Bedienung.
- Noch im Spiel prüfen, ob der Client das Addon lädt, der komplette Snapshot kopiert wird, beide Tooltip-Arten funktionieren und Meldungen auf Deutsch und Englisch korrekt zugeordnet werden. Bei Fehlern bitte nur anonymisierte Beispiele verwenden.
