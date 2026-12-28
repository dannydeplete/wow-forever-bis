# Projektstatus

Stand: 28.12.2026 · FORGE

## Aktueller Fokus
- Phase 1: Konto- und Cloud-Synchronisierung absichern.
- Die Website läuft bereits; die vorhandene Oberfläche und produktive Nutzerdaten werden nicht ersetzt.
- Nächster Schritt: tatsächliche RLS- und Zwei-Konten-/Zwei-Geräte-Tests, dann sichere Zusammenführung unterschiedlicher Datenstände.

## Fortschritt je Phase
- Phase 1 · In Arbeit: Auth, Gastmodus, Rollenprüfung, accountbezogener Speicher, Versionskonflikte, Backup/Export und Altimport implementiert; Live-Abnahme offen.
- Phase 2 · Grundlagen vorhanden: geschützte Admin-Navigation, Qualitätsinspektor, Item-Korrekturen und Icon-Registry; serverseitiger Admin-Audit offen.
- Phase 3 · Geplant: Raid-Management mit HR/SR.
- Phase 4 · In Arbeit: Armory, persönliche BiS-Listen, Gear-, Enchant- und Farm-Planer sowie WoWSims-Presets vorhanden; weitere Ausbaustufen offen.
- Phase 5 · Grundlagen vorhanden: persönliche Matrixansichten; Farbthemen offen.
- Phase 6 · Geplant: Addon und Spiel-/Website-Datenaustausch.

## Dieser Arbeitslauf
- Repository-Bestand, Auth-/Cloud-Code und SQL-Migrationsdateien geprüft.
- ROADMAP.md und PROGRESS.md als zentrale Dokumentation eingerichtet.
- Mobile öffentliche Statusseite wird bei jedem Pages-Build direkt aus PROGRESS.md generiert.
- Drei lokale Regressionstests für Konfliktentscheidung und Payload-Validierung bestanden; Statusgenerierung und HTML-Escaping geprüft. Keine Änderung an produktiven Auth-/Cloud-Abläufen.

## Tests und offene Risiken
- Snapshot-SQL definiert nutzerbezogene RLS und schließt anonyme Auth-Sessions aus; produktive Berechtigungen wurden in diesem Arbeitslauf noch nicht getestet.
- Konfliktauflösung ist derzeit eine bewusst bestätigte Auswahl zwischen lokalem und Cloud-Stand, keine feldweise Zusammenführung.
- Altimport in bereits gefülltes Konto ist nicht vorgesehen; alte Daten bleiben unangetastet.
- Live-Tests von Login, E-Mail-Bestätigung, Recovery, Admin-Autorisierung und geräteübergreifendem Verhalten stehen aus.
- README.md beschreibt teilweise noch ältere lokale Speicher- und Datenstände; bei der nächsten funktionalen Änderung aktualisieren.

## Letzte verifizierte Veröffentlichung
- e5a9c8fff8adb4e451e751cf92e50da1972bd5e1 · Cloud-Snapshot-Abgleich mit Versionsschutz.
- 609c77408b994a1d36228aaa7060324f0a32b135 · Admin-Rollenprüfung.
- 51486fe69525cbd6754d0d1fd73c613da6b45db1 · Anmeldung und Gastnavigation.
- GitHub Actions meldete für e5a9c8f erfolgreiche Pages-Veröffentlichung und erfolgreichen Armory-/Character-Test.
- Der Statusseiten-Commit ist separat im Git-Verlauf und den Actions sichtbar; seine Veröffentlichung muss nach dem Push geprüft werden.
