# Projektstatus

Stand: 28.12.2026 · FORGE

## Aktueller Fokus
- Phase 1: Konto- und Cloud-Synchronisierung absichern.
- Nächster Schritt: Browser-Abnahme der neuen Konfliktoberfläche und Zwei-Konten-/Zwei-Geräte-Tests inklusive Anmeldung, E-Mail-Bestätigung und Recovery; danach persönliche Profile und Main-/Twink-Zuordnung.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport und basisgestützte Cloud-Konfliktzusammenführung vorhanden; reale Browser-Abnahme offen.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; serverseitiger Admin-Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Nach erfolgreicher Synchronisierung wird ein kontogebundener Basis-Snapshot gespeichert. Revision und SHA-256-Fingerprint müssen bei späterer Nutzung übereinstimmen.
- Neuer Schalter „Zusammenführung prüfen“ bei Cloud-Konflikten: eindeutige Änderungen werden anhand von drei Ständen kombiniert; zeitgleiche Änderungen an demselben Eintrag oder Einstellung benötigen je eine ausdrückliche Auswahl. Löschungen werden berücksichtigt.
- BiS-Listen, Matrixansichten, Gear-Profile und Charaktere werden auf Datensatzebene verglichen; sonstige Einstellungen auf Speicherschlüsselebene. Keine feldweise Verschmelzung innerhalb eines einzelnen Datensatzes.
- Beide ursprünglichen Stände werden vor der bestätigten Cloud-Aktualisierung lokal gesichert. Cloud-Revision, Basis und lokaler Fingerabdruck werden erneut geprüft; eine abgelehnte Versionsaktualisierung lässt lokale Daten unangetastet.
- Versionsprüfung zusätzlich verschärft: falls Inhalt trotz unveränderter Remote-Revision abweicht, erfolgt kein stilles Überschreiben konkurrierender Änderungen.
- 24 Node-Regressions-/DOM-Tests und vollständige JavaScript-Syntaxprüfung bestanden. Echter Chromium-Start in dieser Umgebung nicht möglich (Browser-Binary fehlt); keine reale Browser- oder E-Mail-Abnahme behauptet.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test. Pages-Deployment 52336393623 und Armory-/Character-Test 52336393540 erfolgreich.
- 6231a81d3aea0b32c30329387d8e2573e3d17610 · Dokumentationsnachtrag zur Veröffentlichung.
- b924276e6ba1a0ff96504aa61f729191dda387de · FORGE-Dokumentation, Statusseite und Cloud-Regressionstests; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
