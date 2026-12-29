# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: sicheren Registry-Merge und Build-Vorschau zur Veröffentlichung freigegebener Korrekturen implementieren; danach Veröffentlichungshistorie, Rollback und Status für veröffentlichte/ersetzte Vorschläge. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Item-Korrekturvorschläge und Owner-Review vorhanden; gemeinsame Registry-Veröffentlichung, Icon-/Quellenverwaltung offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Vorhandenen Item Correction Editor im Data Quality Center an eine zentrale, geschützte Vorschlagsliste angeschlossen. Admin/Owner können Korrekturen mit numerischer Item-ID aus veröffentlichten BiS-Metadaten, Itemname, Feld, beobachtetem Wert, neuem Wert, Quelle und Begründung einreichen. Kein direktes Kopieren ungeprüfter Registry-Einträge aus dem Editor. Liste ist paginiert, filterbar (offen/freigegeben/abgelehnt/alle) und enthält Einreichungs-/Prüfzeitpunkte und UUIDs.
- Supabase-Migration 20261229144703: private RLS-Tabelle item_correction_proposals, keine direkten Client-Grants; private SECURITY DEFINER-Funktionen mit leerem search_path und öffentliche SECURITY INVOKER-RPC-Hüllen. Jeder Aufruf prüft die Live-Staff-Rolle und gültige zugehörige Auth-Session. Nur Owner dürfen prüfen; Rollen-Zeilensperre verhindert gleichzeitige Rollenentziehung während der Transaktion. Keine Änderung an veröffentlichten Itemdaten.
- Server validiert Item-ID, Feldmuster, erlaubte Slots, numerischen Bereich, Quell-/Begründungslänge, skalaren Ausgangswert und Abweichung. Pro Item/Feld höchstens ein offener oder freigegebener Vorschlag; eine Ablehnung gibt die Sperre frei. Review ist einmalig pending → approved/rejected mit serverseitigem Reviewer und Zeitstempel. Ein Owner darf auch einen eigenen Vorschlag bewusst prüfen (kein Vier-Augen-Zwang). Direkte privilegierte SQL-Änderungen außerhalb der RPC bleiben administrativ möglich.
- UI überprüft vor Freigabe und Export die aktuell geladenen BiS-Metadaten (exakte ID/Name/Ausgangswert; vorhandener Stat-Key), verlangt Bestätigung und zeigt unklare Netzwerkresultate ohne automatische Wiederholung an. Der Server hat noch keine verifizierte Kopie des veröffentlichten Itemkatalogs; er kann die fachliche Identität und Quellenrichtigkeit nicht unabhängig prüfen. Daher ist Status approved ausdrücklich **nicht veröffentlicht**.
- Owner können nur freigegebene, weiterhin passende Vorschläge als einzelnes Registry-Fragment kopieren. Fragment muss bewusst konfliktfrei in data/item-corrections.json zusammengeführt und von der vorhandenen Pipeline geprüft werden; keine automatischen GitHub-Writes aus dem Browser. Mehrere Felder desselben Items mit unterschiedlichen Quellen, gültige Stat-Keys, Registry-Konflikte und Ausgangswertprüfung müssen beim künftigen Merge verbindlich behandelt werden. Bis Veröffentlichung/Ersetzen modelliert ist, blockiert eine Freigabe weitere Vorschläge für dasselbe Feld. Bestehende Registry unverändert.
- Live-SQL-Integrationstest mit drei synthetischen Konten und vier Sessions bestanden: Einreichung, Validierung (ungültige Felder/negative/Boolean/No-op), Duplikatsperre, Owner-Freigabe/Ablehnung, Stale-Review, erneute Einreichung nach Ablehnung, Audit-Metadaten, Admin/User/Gast/abgelaufene/anonymous Ablehnung, Rollback. Alle Fixture-Zeilen zurückgerollt; Sequenznummern können Lücken enthalten. Test: tests/item-correction-proposals.integration.sql.
- 53 Node-Regressions-/DOM-Tests und vollständige JS-Syntaxprüfung bestanden. Keine echte angemeldete Browser-/REST-Abnahme; UI-Checks können bei direktem Owner-RPC umgangen werden, der nächste Veröffentlichungsschritt muss deshalb Katalog-/Registry-Prüfung serverseitig bzw. in CI erzwingen.
- Security Advisor: beabsichtigte Info für RLS ohne Client-Policies bei privater Vorschlags-/Audit-Tabelle; bestehende Hinweise zum event_trigger rls_auto_enable und deaktivierter Leaked Password Protection unverändert. Kein kostenpflichtiges Upgrade.
- Vorherige Ergebnisse bleiben bestehen: Owner-Benutzer- und Rollenverwaltung mit Audit, dynamische Admin-Rollenprüfung; Discord/Battle.net-Machbarkeit (Entwicklerzugänge offen), private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- 476cb2fbbbfd8c9f2313bb63e625107d245feab6 · geschützte Item-Korrekturvorschläge und Owner-Review; Pages-Deployment 52546071941 und Armory-/Character-Test 52546071973 erfolgreich.
- 8b926742b4638e144c33ec32ffd8dfdc5d4eabe3 · sichere Owner-Rollenänderungen und Audit-Historie; Pages-Deployment 52543466668 und Armory-/Character-Test 52543466660 erfolgreich.
- 72e2b7727b53a3001749b3a000152b583471d556 · serverseitig geschützte Owner-Benutzerübersicht; Pages-Deployment 52523697003 und Armory-/Character-Test 52523697045 erfolgreich.
- 0a4f6f4ec0243ab23000a58c8122a6ad429380ba · dynamische Rollenprüfung und OAuth-Machbarkeit; Pages-Deployment 52353597181 und Armory-/Character-Test 52353597184 erfolgreich.
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
