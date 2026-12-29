# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: serverseitigen Lifecycle für zurückgenommene/ersetzte Vorschläge, Abgleich erfolgreich ausgeführter Einzel-Deployments und sichere Rücknahme bei veraltetem Quellwert prüfen; danach Icon-/Quellenverwaltung. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Item-Korrekturvorschläge und Owner-Review vorhanden; sicherer Registry-Merge, CI-Gate und isolierte Modell-Build-Vorschau vorhanden; append-only Historie, isolierte Rücknahme und Live-Release-Anzeige vorhanden; serverseitiger Lifecycle und Icon-/Quellenverwaltung offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- data/item-correction-history.json enthält geordnete Add-/Withdraw-Ereignisse mit Proposal-ID. CI rekonstruiert daraus die komplette v2-Registry und blockiert Inkonsistenzen, wiederverwendete historische IDs oder Konflikte desselben Itemfeldes. Auf Push wird die Ereignisfolge gegen den vorherigen Commit auf unveränderten Präfix geprüft. Git-Operator bleibt vertrauenswürdig; kein kryptografischer DB-Review-Nachweis.
- scripts/item_correction_history.py ermöglicht Addition oder Rücknahme genau einer aktiven Proposal-ID mit obligatorischer Begründung; beide über zwei isolierte Modell-Builds und Delta-Prüfung. Bei Rücknahme wird der unveränderte Quellwert wieder wirksam; andere Feldkorrekturen bleiben erhalten. Ausgabe enthält Kandidat und neue Historie, optional ausschließlich neue Reportdatei; keine automatische Registry-Änderung. Stale Ausgangswert der bestehenden Registry blockiert die Rücknahmevorschau bewusst, bis eine gesonderte Recovery-Strategie vorliegt.
- Pages-Artefakt enthält data/item-correction-publication.json (Commit, GitHub-Run, Attempt, minifizierte Ereignisse ohne Quellen-/Begründungstexte). Erzeugung nur nach Übereinstimmung der aktiven Historie mit Item- und Modell-Korrekturreports. Das über die Live-Website geladene Artefakt zeigt den tatsächlich ausgelieferten aktiven Stand, nicht Git-HEAD. Historische Ledger-Ereignisse können in einem nie ausgelieferten Zwischencommit entstanden sein und sind kein Nachweis einzelner früherer erfolgreicher Deployments.
- Admin-Vorschlagsliste lädt das öffentliche Artefakt ohne Cache-Anforderung bei jedem Abruf erneut; exakte Proposal-/Item-ID, Name, Feld und alte/neue Werte müssen übereinstimmen. Zeigt aktiv, zurückgenommen, Konflikt oder Freigabe ohne nachgewiesene Veröffentlichung; ausgeführte/konfliktbehaftete Exportaktionen werden blockiert. Bei fehlendem/ungültigem Nachweis keine falsche Veröffentlichungsaussage. Das UI ändert keinen DB-Status. Supabase-Freigaben bleiben approved und blockieren bis zum Lifecycle-Ausbau weitere Vorschläge für dasselbe Feld.
- 20 Python- und 54 Node-Tests lokal bestanden, JS-Syntaxprüfung bestanden. Neue Tests: unveränderlicher Präfix, korrekte isolierte Rücknahme einer von mehreren Korrekturen, aktive/entfernte IDs, Wiederverwendung gesperrt, inkonsistente Reports, stale Baseline und korrekte UI-Zustände. Keine produktive Korrektur oder DB-Schreiboperation; Pages-Deployment und Armory-/Character-Workflow erfolgreich; Historienprüfung, isolierte Modellvorschau und Paketierung des Release-Nachweises in CI erfolgreich.
- Vorherige Ergebnisse bleiben bestehen: isolierte Modell-Build-Vorschau, Registry v2, zentrale geschützte Vorschläge, Owner-Review und Rollback-SQL-Test; Owner-Rollenverwaltung und Audit; dynamische Admin-Rollenprüfung; private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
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
