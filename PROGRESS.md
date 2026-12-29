# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: zentrale Datenquellenverwaltung und Icon-Review/Export im Browser, danach Phase 3 HR/SR. Fehlende Archivbelege und automatischer DB-/Deploy-Abgleich bleiben offen. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Item-Korrekturvorschläge und Owner-Review vorhanden; sicherer Registry-Merge, CI-Gate und isolierte Modell-Build-Vorschau vorhanden; append-only Historie, isolierte Rücknahme und Live-Release-Anzeige vorhanden; Owner-only Freigabe-Rücknahme mit Audit und erneutem Vorschlag vorhanden; Einzel-Deployment-Archiv und explizite Source-Drift-Rücknahme vorhanden; zentrale Icon-Prüfung und Git-Override-Verwaltung vorhanden, Quellenverwaltung und Browser-Review offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Neue zentrale Icon-Prüfung: bereits registrierte Zuordnungen werden bei 404 oder Netzwerkproblemen nicht automatisch ersetzt. Numerische Item- und Tooltip-ID, Name, Mehrdeutigkeiten und konkurrierende Kandidaten werden geprüft; fehlende IDs, Konflikte, defekte CDN-Dateien und nicht verfügbare Prüfungen werden separat ausgewiesen. Bekannte Zuordnungen bleiben bei CDN-Ausfall erhalten. Automatischer Fallback nur bei unregistriertem, eindeutigem Item und fehlender/defekter Kandidatendatei, auf fester CDN-Adresse.
- Git-geprüfte Icon-Overrides in data/item-icon-overrides.json (initial leer): exakte ID und Name, erwarteter Registry-Basiswert, neuer Icon-Name, Quelle und Begründung; --preview validiert ohne Dateischreibvorgang. Fehlerhafte/mehrdeutige oder nicht verifizierbare Overrides blockieren Release. Basis-Registry bleibt unverändert; Entfernen des Overrides stellt Basis wieder her. Modell übernimmt Override nur bei eindeutiger Identität. CDN-Erreichbarkeit allein bestätigt nicht die inhaltlich korrekte Grafik; manuelle Prüfung erforderlich. Keine realen Overrides aktiviert.
- Adminbereich: durchsuchbarer, filterbarer Icon-Prüfbericht aus dem veröffentlichten Build mit Statuszählung, Quelle und Registry-/Prüfkandidat. Bericht ist öffentliches statisches JSON (keine persönlichen Daten), Anzeige nur im Adminbereich, keine Schreibrechte im Browser. 37 Python-Tests und 57 Node-Tests lokal bestanden, Syntaxprüfung bestanden. Echter Browser-Test und Icon-Review/Export offen; Deployment wird nach Commit geprüft.

## Vorheriger Arbeitslauf
- data/item-correction-deployments.json: append-only Archiv einzelner erfolgreicher Pages-Deployments, Run-ID, Attempt, Build-Commit, Workflow-Head, UTC-Erfassungszeit, SHA256 des ausgelieferten Receipts, Eventanzahl und tatsächlich aktive Proposal-IDs. Kein pauschales Schließen von Git-Historie auf veröffentlichte Korrekturen; nur aktive IDs im betreffenden Release werden erfasst. CI prüft die Historienfolge auf unveränderten Präfix; identische Run/Attempt-Wiederholung ist idempotent.
- GitHub Actions archiviert ausschließlich nach erfolgreichem Deploy-Step auf main, per isoliertem Worktree auf aktuellem main, normalem Fast-Forward-Push und [skip ci]. Ändert nur das Archiv. Bei konkurrierendem Commit/Timeout/Abbruch kann Eintrag fehlen; kein Force-Push, Website bleibt veröffentlicht, Warnung und kontrollierte Nachprüfung erforderlich. Keine rückwirkende Erfassung historischer Releases ohne Receipt; keine automatische Supabase-Statusänderung. Ein Git-Operator bleibt vertrauenswürdig; Archiv ist nicht kryptografisch attestiert.
- scripts/item_correction_history.py unterstützt explizite Rücknahme einer Korrektur bei geänderter Quelle via --withdraw ID --recover-current JSON-Wert --reason. Exakte Item-ID/Name/Attribut und aktueller gültiger Rohwert müssen übereinstimmen, tatsächlicher Drift erforderlich; fehlende/mehrdeutige Items oder fehlende Werte werden nicht erraten. Nur ein hypothetischer Vorher-Build setzt alten erwarteten Quellwert im Speicher; Kandidat verwendet unveränderte aktuelle Rohdaten, prüft alle übrigen Korrekturen und vergleicht beide Modelle auf zulässige Felder. Ursprüngliches Review bleibt unverändert. Kein Schreibvorgang in produktiven Dateien.
- Bestätigter Rücknahmewert wird im Git-Historienevent festgehalten und vor normalem Deployment auf dem frisch erzeugten Katalog erneut geprüft, bis ein erfolgreich erfasstes Release diesen Eventpräfix enthält. Danach sind normale Quellenupdates möglich. Zusätzlicher Quellenwechsel vor Deployment stoppt Veröffentlichung; Recovery aus fehlendem oder umbenanntem Item bleibt bewusst blockiert.
- 27 Python-Tests lokal bestanden (7 neu), einschließlich historischer Zwischenereignisse ohne aktive Veröffentlichung, idempotenter Receipt-Erfassung, Konflikt/Präfixschutz, expliziter Recovery inklusive Quellwert bereits gleich Korrekturziel, Drift weiterer Felder und CI-Nachprüfung. Python-Syntaxprüfung bestanden; 56 Frontend-Tests in CI unverändert. Keine produktiven Itemkorrekturen noch Supabase-Nutzerdaten geändert. Pages-Deployment und Armory-/Character-Workflow erfolgreich; 27 Python- und 56 Node-Tests in CI bestanden. Erster Archiv-Eintrag nach erfolgreichem Deploy-Step auf main verifiziert (Run 52567833856, Attempt 1, aktive Proposal-IDs: 0).
- Vorherige Ergebnisse bleiben bestehen: Owner-only Freigabe-Rücknahme und neuer Vorschlag möglich, Registry-Historie und isolierte Modellvorschau, Live-Release-Nachweis, zentrale geschützte Vorschläge, Owner-Rollen-Audit, private Profile, Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- ef654e6131fa99cfb58a1666bd8026f5476a2e2a · erfolgreiche Deployment-Archivierung und Source-Drift-Rücknahme; Pages-Deployment 52567833856 und Armory-/Character-Test 52567833806 erfolgreich. Erster Archiv-Eintrag verifiziert.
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
