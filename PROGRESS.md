# Projektstatus

Stand: 28.12.2026 · FORGE

## Aktueller Fokus
- Phase 2: Admin Control Center absichern und ausbauen; Phase 1 Browser-Abnahme bleibt offen.
- Nächster Schritt: serverseitig geschützte, zunächst schreibgeschützte Owner-Benutzer-/Rollenübersicht mit minimalem Datenumfang und Zugriffstests; danach gesicherte Rollenänderungen mit Audit und Owner-Schutz. OAuth-Anbindung erst bei verfügbaren Entwicklerzugängen und verifizierter Kostenfreiheit.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und echte externe Verknüpfungen offen; OAuth-Machbarkeit recherchiert.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; bestehende RLS/Grants geprüft und dynamische Rollenprüfung erweitert; sichere Benutzer-/Rollenverwaltung und Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Admin Control Center prüft bei Einstieg, Rückkehr zum sichtbaren Admin-Tab und manuellem Refresh die aktuelle Auth-Identität und die eigene Rolle aus Supabase erneut. Auch normale Benutzer können im Kontodialog ihre Berechtigung aktualisieren, z. B. nach einer Rollenfreigabe.
- Bei Fehler oder fehlender Rolle Admin-Navigation und Inhalte entfernen; aktiver Admin-Bereich wechselt zur Item-Ansicht. Sitzungswechsel oder Recovery invalidieren laufende Prüfungen sofort. Parallele Rechecks werden zusammengefasst, ein verspätetes Ergebnis kann keine invalidierte Rolle wiederherstellen. Admin-Diagnose ist während der Prüfung inaktiv.
- Live-Schema geprüft: admin_roles hat nur SELECT für authenticated mit eigener UID und Ausschluss anonymer Auth-Sitzungen; anon hat keine Tabellenrechte. Konto-Snapshots bleiben auf eigene UID beschränkt. Owner/Admin haben keine direkten Rollenwrites. Der vorhandene Adminbereich ist eine lokale Diagnose mit Korrekturvorlagen, keine serverseitige Schreibverwaltung. GitHub-Berechtigungen bleiben für Veröffentlichungen erforderlich.
- 38 Node-Regressions-/DOM-Tests und vollständige JavaScript-Syntaxprüfung bestanden. Der erweiterte synthetische Owner-/Admin-/Revocation-Test in tests/account-rls.integration.sql konnte wegen einer abgelaufenen SQL-Bestätigung nicht ausgeführt werden; die vorherige RLS-Abnahme bleibt gültig. Keine Schema- oder produktiven Nutzerdaten geändert.
- Discord: Supabase unterstützt den Anbieter nativ; Discord-Developer-App, Client-ID/Secret und Callback müssen konfiguriert werden. Bewusste Verknüpfung mit bestehendem Konto über linkIdentity; manuelles Linking muss aktiviert und inkl. doppelte Identitäten/Return-URL getestet werden. [Discord-Dokumentation](https://supabase.com/docs/guides/auth/social-sign-in/auth-discord), [Identity Linking](https://supabase.com/docs/guides/auth/auth-identity-linking).
- Battle.net: Blizzard bietet OAuth; Supabase ermöglicht generische OAuth/OIDC-Provider auch im Free-Plan (bis zu drei). Kompatibilität, PKCE, stabile Identität, ggf. fehlende E-Mail, konkreter Anbieterpreis und Bedingungen müssen mit registrierter Entwickleranwendung verifiziert werden. Keine Gleichsetzung einer Battle.net-Identität mit einem Forever-Charakter. [Supabase Custom Providers](https://supabase.com/docs/guides/auth/custom-oauth-providers), [Blizzard OAuth-Beispiel](https://github.com/Blizzard/oauth-client-sample). Keine Provider aktiviert, keine Schlüssel im Repository.
- Vorheriger Lauf: privates, kontogebundenes Profil mit Anzeigename und genau einem Main, Main-/Twink-Labels im Dashboard und Charakterbogen, Snapshot-Integration; keine öffentliche Profilseite. Ältere offene Tabs vor Cloud-Sync neu laden, da sie den Profilschlüssel ablehnen können.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen. Clientseitige Rollenprüfung ist nur UX-Schutz, keine Sicherheitsgrenze für künftige serverseitige Admin-Schreibfunktionen. Ohne aktive Prüfung sind Rollenänderungen nicht sofort sichtbar; jede künftige privilegierte Serveroperation muss unabhängig autorisieren.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- 0a4f6f4ec0243ab23000a58c8122a6ad429380ba · dynamische Rollenprüfung und OAuth-Machbarkeit; Pages-Deployment 52353597181 und Armory-/Character-Test 52353597184 erfolgreich.
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
