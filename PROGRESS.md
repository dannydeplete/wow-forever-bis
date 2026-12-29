# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: verifizierte Veröffentlichungshistorie, Rollback und Status für veröffentlichte/ersetzte Vorschläge. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Item-Korrekturvorschläge und Owner-Review vorhanden; sicherer Registry-Merge, CI-Gate und isolierte Modell-Build-Vorschau vorhanden; Veröffentlichungshistorie, Icon-/Quellenverwaltung offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- scripts/preview_item_release.py baut auf Basis einer identischen temporären Kopie der Rohdaten, Registry, BiS-Quelldaten, Klassenspezifikationen und optionalen WoWSims-Presets zwei vollständig normalisierte Modelle (bestehende Registry vs. Kandidat). Beide durchlaufen die vorhandene Modellvalidierung. Keine Änderungen an Eingabedateien oder Live-Website, temporäre Modelle werden entfernt. Optionales neues lokales Reportfile mit Eingabe-SHA256, geändertem Feld, Item-ID und Kandidaten; kein Export im synthetischen Modus.
- Vergleich erzwingt identische Item-Identitäten, BiS-Zuordnungen, Presets und alle übrigen Modellbereiche (außer generiertem Zeitstempel); auch am Zielitem sind nur exakt freigegebene Felder und deren Review-Metadaten zugelassen. Abweichung blockiert die Vorschau. Korrekturen verändern bewusst keine BiS-Quellrankings oder WoWSims-Preset-Platzierungen.
- Normalisierter Modellbuilder prüft jetzt die eindeutige Item-ID und den Namen bei korrigierten Records; blockiert falsche Tooltip-Zuordnung und verlorengegangene Werte. Korrekturen an Slot/Itemlevel werden zusätzlich in catalogSlot/itemLevel übernommen, auch wenn WoWSims einen ursprünglichen Wert lieferte; Review-Quelle und Proposal-ID bleiben je Feld nachvollziehbar.
- GitHub Actions führt nach Icon-Verifizierung einen synthetischen isolierten Test auf dem frisch gebauten realen Katalog aus. Nur ein geeigneter noch nicht korrigierter Itemlevel wird im temporären Modell verändert. Keine Fixture in Registry, Git oder Pages; kein Testexport. Anschließend normaler Build mit unveränderter echter Registry. Wenn kein passendes Testitem gefunden wird, stoppt der Test bewusst. Fehlende WoWSims-Datei bleibt als vorhandener Fallback erlaubt.
- Lokal 15 Python-Tests (10 bestehende, 5 neue einschließlich echter Modellskripte mit synthetischen Fixtures) bestanden, vollständige Python-Syntaxprüfung bestanden. Normale Frontend-Tests in CI unverändert. Keine produktiven Itemkorrekturen oder Supabase-Schreiboperationen. GitHub-Deployment und Armory-/Character-Workflow erfolgreich; 53 Frontend-Tests in CI bestanden. Synthetischer Modelltest auf frischem Katalog erfolgreich.
- Freigabe-Export und Vorschau sind weiterhin kein kryptografischer Nachweis eines DB-Reviews. Git-Operator gleicht den Status mit der Owner-Liste ab; keine automatische Veröffentlichung oder Statusänderung in Supabase. Keine real angemeldete Browser-Abnahme. Verschiedene spätere Quellsnapshots können andere Ergebnisse liefern, daher erneute CI-Prüfung beim Deployment.
- Vorherige Ergebnisse bleiben bestehen: sichere Registry v2, zentrale geschützte Vorschläge, Owner-Review und Rollback-SQL-Test; Owner-Rollenverwaltung und Audit; dynamische Admin-Rollenprüfung; private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- 553a0ed24b1dea264d897650a5380627666b27f8 · isolierte Modell-Build-Vorschau und Review-Provenienz; Pages-Deployment 52561635115 und Armory-/Character-Test 52561635305 erfolgreich.
- 544cf0fbc1ac67b7d73422d6edd085084288631d · sichere Release-Vorschau und Registry-Gate; Pages-Deployment 52559655817 und Armory-/Character-Test 52559655770 erfolgreich.
- 476cb2fbbbfd8c9f2313bb63e625107d245feab6 · geschützte Item-Korrekturvorschläge und Owner-Review; Pages-Deployment 52546071941 und Armory-/Character-Test 52546071973 erfolgreich.
- 8b926742b4638e144c33ec32ffd8dfdc5d4eabe3 · sichere Owner-Rollenänderungen und Audit-Historie; Pages-Deployment 52543466668 und Armory-/Character-Test 52543466660 erfolgreich.
- 72e2b7727b53a3001749b3a000152b583471d556 · serverseitig geschützte Owner-Benutzerübersicht; Pages-Deployment 52523697003 und Armory-/Character-Test 52523697045 erfolgreich.
- 0a4f6f4ec0243ab23000a58c8122a6ad429380ba · dynamische Rollenprüfung und OAuth-Machbarkeit; Pages-Deployment 52353597181 und Armory-/Character-Test 52353597184 erfolgreich.
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
