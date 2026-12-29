# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: Abgleich erfolgreich ausgeführter Einzel-Deployments und sichere Rücknahme bei veraltetem Quellwert; danach Icon-/Quellenverwaltung. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Item-Korrekturvorschläge und Owner-Review vorhanden; sicherer Registry-Merge, CI-Gate und isolierte Modell-Build-Vorschau vorhanden; append-only Historie, isolierte Rücknahme und Live-Release-Anzeige vorhanden; Owner-only Freigabe-Rücknahme mit Audit und erneutem Vorschlag vorhanden; Deployment-Einzelabgleich und Icon-/Quellenverwaltung offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Supabase-Migration 20261229163729_item_correction_retirement_lifecycle: additive Rücknahmefelder (Owner, Zeitpunkt, Begründung) in der privaten Vorschlagstabelle; bestehende Review-Entscheidung unverändert. Partial-Unique-Index schützt weiterhin höchstens einen aktiven pending/approved-Vorschlag pro Itemfeld, lässt aber neue Vorschläge nach endgültiger Rücknahme zu. Keine produktiven Vorschläge vorhanden (vor Migration 0).
- Owner-only retire_item_correction RPC mit Live-Rollen-/Sitzungsprüfung, expliziter Begründung (1–1000 Zeichen), atomischem Update nur bislang aktiver approved-Vorschläge und Wiederholungsschutz. Neue list_item_corrections_v2 RPC für Status retired und Auditdaten; alter Listen-RPC bleibt kompatibel und blendet zurückgezogene Freigaben aus. Private SECURITY DEFINER und öffentliche SECURITY INVOKER, leere search_path, keine direkten Client-Tabellenrechte. RLS unverändert.
- Frontend: separater Filter „Freigabe zurückgezogen“, Owner-Aktion mit Begründung und Bestätigung, Anzeige der Auditdaten. Der öffentliche Releasezustand bleibt unabhängig (kann nach Rücknahme noch aktiv sein). Kein Export zurückgezogener Freigaben; bei unbekanntem RPC-Ergebnis keine automatische Wiederholung. Eine Rücknahme ist endgültig; neue Korrektur ist neuer Vorschlag, separate Prüfung und Veröffentlichung. Bestehende Registry-Korrektur muss ggf. separat zurückgenommen werden; neue Vorschläge nach tatsächlicher Quelländerung gegen aktuellen veröffentlichten Ausgangswert neu prüfen.
- Live-SQL-Integrationstest erweitert und bestanden: Owner/Admin/User, abgelaufene/anonymous Session, leere/zu lange Begründungen, pending/rejected/mehrfache Rücknahme verboten, ursprüngliche Prüfung und Rücknahme-Audit erhalten, alte/neue Listen, neue Vorschlags-ID und erneute Konfliktsperre. Synthetische Nutzer/Sessions/Rows vollständig zurückgerollt (Sequenzlücken möglich). Security Advisor: unveränderte Hinweise (private RLS-Tabellen ohne Client-Policies, bestehender rls_auto_enable Event-Trigger, deaktivierte Leaked Password Protection), keine neuen Hinweise für die neuen RPCs.
- 56 Node-Tests lokal bestanden, JS-Syntaxprüfung bestanden; 20 bestehende Python-Tests werden in CI erneut geprüft. Keine produktiven Vorschlags- oder Nutzerdaten geändert. Pages-Deployment und Armory-/Character-Workflow erfolgreich; 20 Python- und 56 Node-Tests in CI bestanden. Echte angemeldete Browser-Abnahme bleibt offen.
- Autorisierter Git-Operator prüft weiterhin den Live-Owner-Status vor jedem Release; früher kopierte Exporte werden serverseitig nicht automatisch widerrufen, da Git/Pages und Datenbank noch keine gemeinsame autoritative Release-Transaktion haben. Rücknahme in DB ist kein Nachweis einer Rücknahme auf Pages, und ein aktives Item kann bis zum separaten Registry-Release unverändert bleiben.
- Vorherige Ergebnisse bleiben bestehen: Registry-Historie, isolierter Modell-Build und Rücknahmevorschau, Pages-Release-Nachweis, zentrale geschützte Vorschläge, Owner-Rollenverwaltung und Audit, private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- e3a7aee6c17263461614947d158057f32d957da0 · Owner-only Rücknahme-Lifecycle; Supabase-Migration 20261229163729 und SQL-Rollback-Test erfolgreich; Pages-Deployment 52566090392 und Armory-/Character-Test 52566090211 erfolgreich.
- 17fc720ca261f2e1f524539963b648d3c4ce7cd1 · Registry-Historie, Rücknahmevorschau und ausgelieferter Release-Nachweis; Pages-Deployment 52563057453 und Armory-/Character-Test 52563057462 erfolgreich.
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
