# Projektstatus

Stand: 29.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: gesicherte Owner-Rollenänderungen mit Audit und Owner-Schutz, zunächst nur Benutzer ↔ Admin; kein Owner-Wechsel über die Website. Vorher echte Browser-Abnahme der Benutzerübersicht, soweit Testzugang vorhanden. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft, dynamische Rollenprüfung und serverseitige schreibgeschützte Owner-Benutzerübersicht vorhanden; Rollenänderungen und Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Im Admin Control Center ist für Owner eine eigene schreibgeschützte Benutzer-/Rollenübersicht verfügbar: 25 Konten pro Seite, maskierte E-Mail-Adresse, Account-ID, Rolle, Registrierungsdatum und E-Mail-Bestätigung. Keine vollständigen E-Mails, privaten Profile, Cloud-Snapshots, Tokens oder Passwörter; keine Speicherung oder Veröffentlichung dieser Übersicht. Anonyme Auth-Konten werden nicht gelistet.
- Neuer Supabase-RPC public.owner_account_directory mit SECURITY INVOKER; private SECURITY DEFINER-Funktion in forge_private mit leerem search_path, serverseitiger Live-Owner-Abfrage, nicht anonymer Auth-Identität, gültiger zugehöriger Session (auth.sessions), Ban-/Ablaufprüfung und expliziten EXECUTE-Grants. Kein direkter Zugriff auf auth.users/session und keine Rollenwrites freigegeben. Gast hat kein EXECUTE; Admin/Benutzer werden unabhängig vom Frontend abgewiesen. Migration 20261229124323 wurde angewandt und gelistet.
- UI lädt Daten nur auf Anforderung, hält sie ausschließlich im Arbeitsspeicher/DOM, räumt bei Rollenprüfung oder Navigation auf und verwirft verspätete Ergebnisse bei Rollen-/Sitzungswechsel. Maskierung erfolgt auf dem Server. Fehler lassen die Liste leer.
- Live-SQL-Integrationstest mit drei synthetischen Konten und vier Sessions bestanden: positive Owner-Abfrage, Maskierung, Seitenlimit, Verweigerung für Admin, Benutzer, anonyme Claims, fremde/abgelaufene/fehlende Sitzung und entzogene Owner-Rolle; Gast-EXECUTE und direkter Auth-Tabellenzugriff ausgeschlossen. Alle Fixtures zurückgerollt. Test: tests/owner-directory.integration.sql. Keine produktiven Konten verändert. Die ältere erweiterte Snapshot-RLS-Testdatei bleibt separat noch ungeprüft.
- 42 Node-Regressions-/DOM-Tests und vollständige JS-Syntaxprüfung bestanden. Keine reale Owner-Browser-/REST-Session getestet. Rollenentzug wird beim nächsten Abruf/bei Recheck erkannt, nicht kontinuierlich in Echtzeit.
- Supabase Security Advisor meldet keine Warnung für den neuen RPC. Bestehende Hinweise: public.rls_auto_enable() (Event-Trigger, nicht normaler RPC; [Anon](https://supabase.com/docs/guides/database/database-linter?lint=0028_anon_security_definer_function_executable), [Authenticated](https://supabase.com/docs/guides/database/database-linter?lint=0029_authenticated_security_definer_function_executable)) und deaktivierter [Leaked Password Protection](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection). Keine ungeprüfte Änderung am Plattform-Trigger und kein kostenpflichtiges Upgrade.
- Vorherige Ergebnisse bleiben bestehen: dynamische Admin-Rollenprüfung; Discord nativ über Supabase, Battle.net ggf. Custom OAuth/OIDC (Entwicklerzugänge/Kompatibilität/Kostenfreiheit offen), private Profile mit Main/Twink, basisgestützte Cloud-Konfliktlösung.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- 72e2b7727b53a3001749b3a000152b583471d556 · serverseitig geschützte Owner-Benutzerübersicht; Pages-Deployment 52523697003 und Armory-/Character-Test 52523697045 erfolgreich.
- 0a4f6f4ec0243ab23000a58c8122a6ad429380ba · dynamische Rollenprüfung und OAuth-Machbarkeit; Pages-Deployment 52353597181 und Armory-/Character-Test 52353597184 erfolgreich.
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
