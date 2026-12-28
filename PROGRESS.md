# Projektstatus

Stand: 28.12.2026 · FORGE

## Aktueller Fokus
- Phase 1: Konto- und Cloud-Synchronisierung abschließen.
- Nächster Schritt: Browser-Abnahme (Login, E-Mail-Bestätigung, Passwort-Recovery, zwei Geräte und Konfliktoberfläche); Discord/Battle.net-Verknüpfungen auf technische Machbarkeit und Kostenfreiheit prüfen. Danach Phase 2: Admin-Autorisierung und Control Center.
- Keine bestehende Oberfläche ersetzt und keine produktiven Nutzerdaten direkt verändert.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionsschutz, Backup/Export, Altimport, Cloud-Konfliktzusammenführung und privates Profil mit Main/Twink vorhanden; reale Browser-Abnahme und externe Verknüpfungen offen.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; serverseitiger Admin-Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Privates persönliches Profil im Kontodialog mit optionalem Anzeigenamen und genau einem auswählbaren Main. Dashboard und Charakterliste zeigen die Zuordnung; Stern-Schalter im Charakterbogen erlaubt Main-Auswahl oder Aufheben.
- Main steht in der Charakterliste und im Dashboard-Dropdown zuerst und wird bei Neustart als aktiver Charakter bevorzugt. Andere importierte Charaktere sind Twinks, sofern ein vorhandener Main ausgewählt ist. Fehlt der Main, wird kein anderer automatisch befördert; die bisherige Referenz kann bewusst gelöscht, geändert oder durch erneuten Import wieder nutzbar werden.
- Profil ist ausschließlich kontogebunden und verwendet den vorhandenen Cloud-Snapshot, keine öffentliche Profilseite, keine neue Datenbanktabelle und keine Auth-Rollen-Metadaten. Konfliktlösung und Altimport behandeln Profil als eigene Einstellung.
- Validierung, Schutz vor veralteten Formularen, Schreibsperre bei laufender Synchronisierung und Schutz ungespeicherter Profildaten bei Cloud-Übernahme.
- 33 Node-Regressions-/DOM-Tests und vollständige JavaScript-Syntaxprüfung bestanden. Kein ausführbares Chromium/Playwright-Browser-Binary in dieser Umgebung; reale Browser-/E-Mail-Abnahme offen.
- Kompatibilität: ältere offene Website-Tabs kennen den neuen Profilschlüssel nicht; vor der Synchronisierung nach Veröffentlichung sollten sie neu geladen werden. Der bisherige Validator weist unbekannte Schlüssel ab.

## Tests und offene Risiken
- Vorheriger transaktionaler Zwei-Konten-RLS-Test auf Supabase bestanden und alle Testfixtures zurückgerollt. Siehe tests/account-rls.integration.sql.
- Ältere Geräte ohne gespeicherte verifizierte Basis können konkurrierende Stände nicht zusammenführen. Ein normaler erfolgreicher Sync legt die Basis für spätere Konflikte an.
- Lokal- und Cloud-Daten sind nicht atomar über beide Systeme hinweg aktualisierbar. Falls nach erfolgreicher Cloud-Aktualisierung die lokale Übernahme fehlschlägt, wird dies ausdrücklich gemeldet; beide Ausgangsstände bleiben als lokale Sicherungen erhalten.
- Der Versionsschutz ist ein clientseitiger Vergleichsfilter; kein serverseitig erzwungener CAS für beliebige direkte API-Clients. RLS bleibt unverändert.
- Lokaler Speicher und IndexedDB bilden keine gemeinsame atomare Transaktion; Backups und erneute Zustandsprüfung reduzieren Risiken, decken aber nicht jede Multi-Tab-Rennbedingung ab.
- Datenbanktests verwenden synthetische Claims, keine echten Login-Sessions oder E-Mails. Live-Tests von Login, E-Mail-Bestätigung, Recovery, zwei Browsern und Admin-UI bleiben offen.
- Keine zusätzlichen Credits oder kostenpflichtigen Ressourcen aktiviert.

## Letzte verifizierte Veröffentlichung
- a633b2763ca67d4f1b7b33411bbdb6eb3edcdae5 · privates Profil und Main/Twink-Verwaltung; Pages-Deployment 52345923285 und Armory-/Character-Test 52345923386 erfolgreich.
- f14f0e103bb9f13e93b7f5064b8332df21f3d0ef · basisgestützte Cloud-Konfliktlösung; Pages-Deployment 52339207776 und Armory-/Character-Test 52339207722 erfolgreich.
- f3b8139a03d999fda50592d7fc920fe902cf79b3 · Dokumentationsnachtrag zur Veröffentlichung.
- a7bb8e50ce066003d544cc3bc06f59be6f1ca4d3 · sicherer Altimport und Zwei-Konten-RLS-Test; beide Actions erfolgreich.
- Veröffentlichungsprüfung abgeschlossen. Dieser reine Dokumentationsnachtrag wird beim nächsten regulären Pages-Build in die Statusseite übernommen.
