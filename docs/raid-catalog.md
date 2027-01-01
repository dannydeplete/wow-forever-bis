# Loot-Katalog abgleichen

Im Adminbereich „Loot-Katalog prüfen“ wählen. Der Vergleich nutzt die vollständigen ID-Listen und die strukturierten Drop-Quellen im geladenen Modell. Nur die Übereinstimmung von Item-ID und Tooltip-ID zählt. Einträge aus Quests oder Händlerquellen erweitern die Instanzlisten nicht.

Bei Abweichungen den Datenbankstand als raid-catalog.json sichern und mit dem Modell aus dem geprüften Pages-Paket vergleichen.

```sh
python scripts/raid_catalog.py raid-catalog.json data/model.json review
```

Der Befehl erzeugt ausschließlich bei Ergänzungen ein neues Prüfverzeichnis. review.sql vergleicht unter Tabellensperre den vollständigen Ausgangsstand. Entfernungen erfordern eine gesonderte Prüfung, damit aktive Reservierungen erhalten bleiben. Das Werkzeug verbindet sich nicht mit Supabase.

Die Änderungen am Modell und die Herkunft der neuen IDs prüfen. allowed.json ist der neue Inhalt des Arrays für rmLootIds in index.html. Den SQL-Entwurf zuerst mit den Integrationstests in einer zurückgerollten Transaktion prüfen. Nach erfolgreicher Abnahme über eine transaktionale Migration einspielen, den Frontendstand veröffentlichen und die Übereinstimmung erneut kontrollieren. Bei einer abweichenden Version einen neuen Abgleich durchführen.
