# Projektstatus

Stand: 28.12.2026 · FORGE

## Aktueller Fokus
- Phase 1: Konto- und Cloud-Synchronisierung absichern.
- Nächster Schritt: Browser-Abnahme mit zwei isolierten Testkonten bzw. Geräten inklusive Login, E-Mail-Bestätigung und Recovery; anschließend gemeinsame Basisversion für sichere Cloud-Konfliktzusammenführung.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionskonflikte, Backup/Export und konfliktfreier Altimport vorhanden; Datenbank-Integrationstest bestanden, Browser-Abnahme offen.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; serverseitiger Admin-Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Transaktionaler Integrationstest mit zwei synthetischen Konten auf der bestehenden Supabase-Datenbank bestanden. Eigener Schreib-/Lesezugriff, Fremdzugriff, Selbstbeförderung, anonyme Claims, ungültige Payload, Client-Löschung und veraltete Versionsfilter geprüft.
- Testfixtures wurden in einer Subtransaktion vollständig zurückgerollt und ihr Nichtvorhandensein geprüft. Keine echten Konten verändert. Wiederholbarer SQL-Test: tests/account-rls.integration.sql.
- Altimport kann jetzt ergänzen: unterschiedliche IDs bei persönlichen BiS-Listen, Gear-Profilen, Matrixansichten und Charakteren sowie bisher fehlende Datenbereiche. Identische Datensätze werden nicht dupliziert.
- Abweichende Versionen desselben Datensatzes oder undurchsichtige Einstellungen stoppen den gesamten Import; keine automatische Konfliktentscheidung. Bestehende und alte Daten bleiben erhalten.
- Zusätzliche Prüfung nach dem asynchronen Backup verhindert erkannte Schreibkonflikte durch zwischenzeitlich geänderte lokale Daten. Bestätigung und Backup vor Import; erneutes Laden wie bisher.
- Elf lokale Node-Regressionstests sowie Syntaxprüfung des vollständigen Inline-JavaScripts bestanden.

## Tests und offene Risiken
- RLS aktiv; Gäste haben keine Leserechte, normale Nutzer keine INSERT-/UPDATE-Rechte auf admin_roles und keine DELETE-Rechte auf Snapshots.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter beim Update; der Datenbanktest belegt dessen Wirkung bei konkurrierenden Revisionen, nicht einen serverseitig erzwungenen CAS für beliebige direkte API-Clients.
- Aktuell keine feldweise Cloud-Konfliktzusammenführung. Altimport blockiert bewusst auch bei unterschiedlichen, nicht einzeln auflösbaren Einstellungen; keine automatische Wiederherstellung gelöschter Datensätze.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen.
- Für diesen Arbeitslauf werden keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und transaktionaler Zwei-Konten-RLS-Test. Pages-Deployment 52336393623 und Armory-/Character-Test 52336393540 erfolgreich.
- b924276e6ba1a0ff96504aa61f729191dda387de · FORGE-Dokumentation, Statusseite und Cloud-Regressionstests; beide Actions erfolgreich.
- 12f6c5a257908b44ad174f96cfd7f3c8f31a020e · erster RLS-Audit als Dokumentationsnachtrag.
- e5a9c8fff8adb4e451e751cf92e50da1972bd5e1 · Cloud-Snapshot-Abgleich mit Versionsschutz.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
