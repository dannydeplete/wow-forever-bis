# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: zentralen Item-Korrektur-Workflow mit serverseitig geschützten Entwürfen und Review vorbereiten; bestehende GitHub-Registry und Datenpipeline prüfen. Echte Browser-Abnahme der Benutzerverwaltung bleibt offen, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige Owner-Benutzerübersicht mit abgesicherten Rollenänderungen und Audit vorhanden; zentrale Itemverwaltung und Review offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Im Owner-Bereich können bestätigte, aktive Benutzer zu Admins ernannt und Admin-Rechte entzogen werden. Expliziter Bestätigungsdialog mit maskierter E-Mail und UUID, erneuter serverseitiger Check der Rolle und Sitzung, Vergleich mit der erwarteten Rolle vor dem Schreiben. Kein Owner-Wechsel, kein Selbst-Entzug, keine Änderung eines anderen Owners, keine direkten Client-Schreibrechte auf admin_roles.
- Supabase-Migration 20261229143434: private SECURITY DEFINER-Funktionen mit leerem search_path und öffentlicher SECURITY INVOKER-RPC-Hülle, explizite EXECUTE-Grants und Live-Owner-Check (inkl. Auth-Session, Ban, Ablauf, nicht anonym). Rollenwrites werden über SHARE ROW EXCLUSIVE-Tabellensperre serialisiert; erneuter Owner-Check nach Sperre, 3s Lock-Timeout. Benutzerrolle bleibt wie bisher ohne admin_roles-Zeile. Vergleich prüft aktuelle Rolle, keine vollständige Änderungsversion; zwischenzeitliche Änderungen, die zur selben Rolle zurückkehren, sind nicht als Konflikt erkennbar.
- Jede erfolgreiche Rollenänderung über die neue RPC erzeugt im selben Datenbank-Commit einen Audit-Datensatz (Zeitpunkt, actor_id, target_id, vorherige und neue Rolle). Paginierte Owner-only-Historie, keine direkten Audit-Lese-/Schreibrechte für Client-Rollen; private RLS-Tabelle ohne Client-Policies. Direkte privilegierte SQL-Änderungen außerhalb der RPC werden nicht protokolliert. Keine Änderung oder Löschung von Konten, keine Besitzerübertragung. Historie enthält UUIDs, keine E-Mail-Adressen oder Zugangsdaten.
- Die UI räumt bei Rollen-/Sitzungswechsel oder Navigation auf, verwirft veraltete Antworten und lädt die aktuelle Seite nach einer Rollenänderung erneut. Bei Verbindungsverlust keine automatische Wiederholung; Ergebnis kann bereits committed sein, deshalb Liste/Historie prüfen. Die Zielrolle wird für andere offene Tabs beim nächsten Berechtigungscheck erkannt, nicht kontinuierlich in Echtzeit.
- Live-SQL-Integrationstest mit fünf synthetischen Konten und vier Sessions bestanden: Beförderung, Herabstufung, zwei Audit-Einträge, stale-write, eigener und fremder Owner-Schutz, ungültige Owner-Zuweisung, unbestätigte Beförderung, Admin/User/abgelaufene/anonymous Ablehnung, Gast-/Tabellen-Grants sowie Rollback. Alle Fixture-Zeilen zurückgerollt; Sequenznummern können Lücken enthalten. Keine produktiven Konten verändert. Test: tests/owner-role-management.integration.sql.
- 47 Node-Regressions-/DOM-Tests und vollständige JS-Syntaxprüfung bestanden. Keine reale Owner-Browser-/REST-Session getestet. Die vorherige Owner-Directory-RLS-Abnahme bleibt gültig.
- Supabase Security Advisor: beabsichtigter Info-Hinweis RLS ohne Policies für private Audit-Tabelle (direkter Clientzugriff soll vollständig verweigert werden). Bestehende Hinweise zu public.rls_auto_enable() (Event-Trigger, nicht normaler RPC) und deaktivierter [Leaked Password Protection](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection) unverändert; keine ungeprüfte Änderung am Plattform-Trigger und kein Upgrade.
- Vorherige Ergebnisse bleiben bestehen: Owner-Benutzerübersicht mit maskierten E-Mails, dynamische Admin-Rollenprüfung; Discord nativ über Supabase, Battle.net ggf. Custom OAuth/OIDC (Entwicklerzugänge/Kompatibilität/Kostenfreiheit offen), private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- 8b926742b4638e144c33ec32ffd8dfdc5d4eabe3 · sichere Owner-Rollenänderungen und Audit-Historie; Pages-Deployment 52543466668 und Armory-/Character-Test 52543466660 erfolgreich.
- 72e2b7727b53a3001749b3a000152b583471d556 · serverseitig geschützte Owner-Benutzerübersicht; Pages-Deployment 52523697003 und Armory-/Character-Test 52523697045 erfolgreich.
- 0a4f6f4ec0243ab23000a58c8122a6ad429380ba · dynamische Rollenprüfung und OAuth-Machbarkeit; Pages-Deployment 52353597181 und Armory-/Character-Test 52353597184 erfolgreich.
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
