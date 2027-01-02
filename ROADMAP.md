# Roadmap – WoW Forever BiS Database & Raid Management

Verbindlicher Arbeitsplan. Vor jeder Änderung PROGRESS.md und aktuellen Git-Stand prüfen. Nur bestehendes Kontingent nutzen, niemals Zusatzcredits oder kostenpflichtige Upgrades. Bestehende Daten, dunkles Design und funktionierende Bedienung erhalten. Die Häkchen stehen für implementierte Teilfunktionen, nicht automatisch für Ende-zu-Ende-Abnahme.

## Phase 1 – Accounts und Cloud-Synchronisierung
- [x] Registrierung, Anmeldung, Gastmodus und Passwort-Recovery im Frontend
- [x] Owner/Admin/User-Rollenabfrage und Admin-Navigationsschutz
- [x] Kontogebundener lokaler Speicher und Cloud-Snapshot-Abgleich mit Versionsprüfung, Backups und Export
- [x] Bewusster Import alter Browserdaten bei leerem Konto
- [x] Transaktionaler RLS- und Versionsschutz-Test mit zwei synthetischen Konten (Rollback bestätigt)
- [ ] Zwei-Geräte-/Browser-Abnahme inkl. E-Mail-Bestätigung und Passwort-Recovery
- [x] Verlustfreier, ausdrücklich bestätigter Altimport in nichtleere Konten bei konfliktfreien Datensätzen
- [x] Cloud-Konfliktzusammenführung mit verifiziertem lokalem Basisstand und Einzelentscheidung pro Datensatz/Einstellung (Logik-/DOM-Tests bestanden)
- [ ] Browser-Abnahme der Konfliktoberfläche und Multi-Tab-Synchronisierung
- [x] Privates persönliches Profil (Anzeigename), Main-/Twink-Zuordnung, Dashboard- und Charakterbogen-Anbindung, Cloud-Snapshot-Integration
- [x] Discord/Battle.net-Verknüpfung technisch recherchieren (Discord nativ, Battle.net ggf. Custom OAuth/OIDC; kein Supabase-Upgrade für bis zu drei Custom Provider laut Free-Plan-Dokumentation)
- [ ] OAuth-Entwickleranwendungen/Provider-Konfiguration und echte Verknüpfung testen (Zugangsdaten fehlen; Battle.net-Kompatibilität/Anbieterbedingungen offen)

## Phase 2 – Admin Control Center
- [x] Datenqualitätsansicht, Icon-Registry und Item-Korrektur-Editor als vorhandene Grundlagen
- [x] Vorhandene Admin-RLS und Grants geprüft; Rollen bei Admin-Einstieg, Rückkehr zum Tab, manuell und bei Sitzungswechsel erneut prüfen bzw. entziehen
- [x] Serverseitig geschützte, schreibgeschützte Owner-Benutzer-/Rollenübersicht (maskierte E-Mail, UUID, Rolle, Registrierung, Bestätigung; paginiert; serverseitiger Rollen- und Sitzungscheck)
- [x] Owner-Rollenänderungen Benutzer ↔ Admin mit expliziter Bestätigung, Live-Autorisierung, Vergleich der erwarteten Rolle, atomarem Audit, Owner-Schutz und SQL-/Logiktests (keine direkten Client-Rollenwrites)
- [x] Owner-only paginierte Rollen-Änderungshistorie (Wer, wann, welches Konto, alte/neue Rolle)
- [ ] Browser-Abnahme der Rollenentziehung und erweiterter transaktionaler Owner-/Admin-RLS-Test
- [x] Zentraler serverseitiger Item-Korrekturvorschlag aus vorhandenen BiS-Metadaten: Quelle, Begründung, Ausgangswert und neuer Wert; geschützte Liste und Prüfung durch Owner
- [x] Freigabe/Ablehnung und unveränderliche Vorschlags-/Prüfmetadaten über RPC; überprüfter Freigabe-Export für freigegebene Vorschläge (keine automatische Veröffentlichung)
- [x] Konfliktfreier Registry-Merge mit lokaler Änderungsvorschau, separater Kandidatendatei und verbindlicher CI-Ausgangswertprüfung; feldbezogene Quellen und Proposal-ID
- [x] Isolierte Komplettvorschau des normalisierten Modells mit identischen Eingaben, Validierung beider Builds, exakter Feld-Differenzprüfung und synthetischem CI-Test; Review-Provenienz im Modell
- [x] Append-only Registry-Ereignishistorie, isolierte Rücknahmevorschau per Proposal-ID und Auslieferungsnachweis im Pages-Artefakt; UI unterscheidet aktiven/zurückgenommenen Release-Stand von Freigabe
- [x] Owner-only Rücknahme einer Freigabe mit Audit, neuer Vorschlag für dasselbe Feld möglich; unabhängiger Live-Release-Status und rückwärtskompatible RPCs; SQL-/Frontend-Tests
- [x] Nach erfolgreichem Pages-Deploy append-only Archiv pro Run/Attempt mit aktiven Proposal-IDs und Receipt-Hash; explizite Rücknahmevorschau bei veraltetem Quellwert und CI-Nachprüfung bis zur erfassten Veröffentlichung
- [ ] Historische Deployments ohne Archivbeleg und fehlgeschlagene Archivwrites gezielt nachprüfen; automat. DB-/Deploy-Abgleich bleibt offen (keine Rückwirkung auf alte ungesicherte Historie)
- [x] Zentrale Icon-Prüfung mit geschützter Registry, expliziten Git-Overrides, Identitäts-/Baseline-Prüfung, Build-Gate und filterbarem Admin-Prüfbericht
- [x] Datenquellen-Diagnose pro Build mit tatsächlichem Fallback-Endpunkt, Snapshot-Status, Quellenabdeckung, Icon-API-Ergebnis und Identitätskonflikten; Admin-Ansicht
- [x] Owner-Icon-Entwurf mit Bildvorschau, expliziter Inhaltsprüfung, erneutem Registry-Basisabgleich, JSON-Export und konfliktfreiem Git-Kandidaten-Merge
- [x] Numerische API-Kandidaten über versionierte Dateiliste mit Kontrollabgleich und CDN-Prüfung auflösen
- [x] Varianten-Icons separat von der Item-Identität prüfen und die verbleibenden Warnungen beibehalten
- [x] Demonheart Spaulders nach Raid- und Herstellungs-ID trennen und die falsche Kettenrüstung ausschließen
- [x] Versionskontrollierte Zuordnungsregel für Raid-Drops und Handwerk, aktive Zonen und Treffer in der Quellenansicht
- [x] Getrennte Setversionen nach ID und Erwerbsquelle, Klassenwahl bei Royal Seal, Armory-Abgleich nach ID
- [ ] Weitere Quellenregeln, verbleibende Mehrdeutigkeiten, echte Browser-Abnahme des Vorschlag-/Review-Workflows

- [x] Admin-Testcenter mit schreibfreiem Szenariengenerator, lokaler Raidcomp und HR/SR-Rollenwechsel
- [ ] Testcenter mit echter Admin-Sitzung auf Smartphone und Desktop abnehmen

## Phase 3 – HR/SR und Raid Management
- [x] Private Raidtermine, Vorlagen, Freigabe per Raidcode, schreibgeschützte Gastansicht und Discord-Text
- [x] Raid-Helper v4 · manuelle Vorschau per Nachrichtenlink oder JSON. Keine Premium-Abhängigkeit
- [x] Raid-Helper-Vorschau mit korrigierbaren Specs und Zielen in freie Aufstellung übernehmen
- [x] Manueller Vergleich zweier Importe im selben Tab mit Absagen, fehlenden Namen, Bank und Auswahl in der freien Planung
- [ ] Echtes Event und Statuszuordnung prüfen, Namensgleichheit manuell auflösen
- [x] Optionale Website-Anmeldung mit Konto oder Gastlink, unabhängig von Discord
- [x] Eigene Teilnahme ändern und absagen, private Teilnehmerliste, offene Plätze, Einplanung mit Kapazitätsgrenze und Ersatzbank
- [ ] Später die obere Navigationsleiste übersichtlicher gestalten. Verwandte Bereiche bündeln, Direktzugriffe und mobile Bedienung erhalten. Größere Designänderung vorher abstimmen.
- [x] Gruppenvorschlag mit Rollenverteilung, Vorschau, Schutz für Bank und fixierte Plätze sowie Versionsprüfung
- [x] Freie Planung im Tab und gespeicherte Aufstellung für Website-Raids, Drag & Drop, Antippen, Rechtsklick-Aktionen und Gruppen als Text
- [x] Fixierte Plätze, Rückgängig, Wiederholen und WoW-Icons mit Kürzeln als Fallback
- [x] Freie Raidcomp mit 9 Klassen, 36 Specs und Build-Varianten, Rollenfilter, Anzahl, Drag & Drop und Zielwahl per Tap
- [x] Sechs Paletten und anpassbare Flächen, Auswahl, Hover, Rahmen und Akzent mit Vorschau, Kontrastkorrektur, Cloud-Sync und Reset
- [ ] Weitere Detailansichten auf feste Farben prüfen, Kontoabgleich auf einem zweiten Gerät testen
- [x] Freie Aufstellung als Vorlage, Archiv, Kontoabgleich und Gastmodus, Namen optional
- [x] Umbenennen, Spec-Wechsel, Gruppenkopie, Bearbeitungssperre im Tab, PNG-Vorschau und priorisierte Buff-Vorschläge je Gruppe
- [ ] Vorlagen und PNG am echten Zweitgerät prüfen
- [x] Mögliche Raid-, Gruppenbuffs und Debuffs anhand der eingeplanten Klassen gemäß WoWSims Forever
- [ ] Im Spiel abgleichen und um Talent- und Begleiterinformationen ergänzen
- [x] Freigabe mit Raidcode, Vorschau, optionalen Namen, Gruppenlink und Widerruf. Änderungen besetzter Plätze stoppen die Freigabe.
- [x] Textimport aus Tabellen und kopierten Gruppen mit Vorschau, Zielkorrektur und Rücknahme
- [x] Gruppensuche und Discord-Text auf Basis der freigegebenen Ansicht mit Gruppenlink
- [ ] Addon- und Screenshot-Import mit Korrekturvorschau, Discord-Veröffentlichung prüfen
- [x] HR und SR über Item-ID, SR-Limit pro Anmeldung, Freigabe und Sperre, Regelhinweise
- [x] Konkurrenzzahlen und Namensübersicht für die Raidleitung, Gast- und Kontozugriff
- [x] Instanzbezogene HR/SR für drei Raids, freie Auswahl für gemischte Raids
- [x] Standard-BiS nach angemeldeter Spec und private Wunschmarkierungen nach gewählter BiS-Liste
- [x] Admin-Abgleich und additive Katalogaktualisierung mit Versionsschutz
- [x] Verdeckte Konkurrenz als feste Raidregel, serverseitig gefiltert, inklusive Export und Testszenario
- [x] Optionale Mehrfach-SR mit Gesamtlimit und Limit je Item, Einzelschritten, Export und Simulation
- [x] Fraktion und Gear-Track für Standard-BiS wählen, vorhandene Ausrüstung berücksichtigen
- [x] HR/SR-Export nach Berechtigung als CSV und JSON sowie kopierbarer Discord-Text ohne Namen
- [x] Raidcomp mit Zusagen und Ersatzbank verbinden, Gruppenplätze getrennt von Anmeldungen verwalten

- [x] Loot-Prüfung und temporäres Vergabeprotokoll der Raidleitung mit Rücknahme und JSON-Export
- [x] Dauerhafte Loot-Historie je Raid mit dokumentierten Rücknahmen und Export
- [ ] Addon-Import und Zusammenführung mit der Loot-Historie
- [x] Persönliche BiS-Wünsche freiwillig je Raid freigeben, vergleichen und zurückziehen
- [ ] Gemessene Upgrade-Vergleiche mit verlässlichen Simulationsdaten ergänzen

## Phase 4 – Charakter- und Gear-Management
- [x] FORGE XII · Private Raidziele im HR/SR-Bereich, Bossfilter und Vergleich bekannter BiS-Ränge für die ausgewählte Armory-Ausrüstung.
- [x] FORGE XI · Farm-Merkliste mit Gruppierung nach Ort und Boss, Fraktionsbezug, kombinierbaren Filtern und Textausgabe.
- [x] Öffentlicher Armory-Import, persönliche BiS-Listen, Gear-Planer, Enchant- und Farm-Planungsgrundlagen; getrennte WoWSims-Presets
- [ ] Charakterverwaltung und Upgrade-Potenzial weiterentwickeln
- [x] Priorisierte Boss- und Farmziele im Dashboard mit Direktsprung, Raid- und Dungeonfilter und Kopierfunktion
- [ ] Enchant-Planung und Farm-Routen weiter ausbauen
- [ ] WoWSims-Integration: gemessene Resultate von statischen Presets unterscheiden
- [x] Persönliches Dashboard mit Charakterfortschritt, Aufgaben und kontoweiten Raidterminen inkl. Kalenderexport

## Phase 5 – Personalisierung
- [x] Lokale persönliche Matrixansichten; in Cloud-Snapshot berücksichtigt
- [x] Individuelle Akzentfarben, Live-Vorschau, Paletten und Reset
- [x] Matrix-Favoriten im Dashboard, Umbenennen und Filterbereiche als Kontoeinstellung
- [ ] Gerätesynchronisierung mit zwei echten Sitzungen abnehmen

## Phase 6 – Eigenes WoW Forever Addon
- [x] Beta mit ZIP im Raid Manager, Snapshots, lokaler Gear-Vorschau, Gruppenprüfung und begrenztem Lootprotokoll
- [x] Persönliche Prioritäten und HR/SR-Markierungen per manuellem Code ins Addon
- [ ] Spieltest mit Interface 16001, echten Tooltip- und Loot-Ereignissen und zwei Sprachen
- [ ] Bestätigte Übernahme des Snapshots in ein dauerhaftes Charakterprofil
- [ ] Import/Export persönlicher BiS-Listen
- [ ] HR/SR-Integration und BiS-Indikatoren in Tooltips
- [ ] Website-/Spiel-Synchronisierung unter Berücksichtigung der technischen Einschränkungen

## Querschnitt
- [x] FORGE X · Schnellsuche, Item-Aktionen, Favoriten, lokaler Verlauf, manuelle Farm-Merkliste und Übernahme in persönliche BiS-Entwürfe.
- [ ] Kontowechsel, Konflikt zweier Geräte und Zurücknavigation am Smartphone prüfen.
- [x] Feedback aus dem Account und geschützter Eingang für Admins und Owner mit Status und Versionsschutz
- [x] 21 Effekte mit Zaubericons und Klassenauswahl für fehlende Effekte in der freien Planung
- [x] Hauptmenüs Datenbank, Charakter, Raids, Account und Admin mit rollenabhängigen Zielen, Hover, Touch und Tastatur
- [x] Gemeinsamer Einstieg „BiS-Listen“ mit Ranglisten und Gearsets, Spec-Abgleich und bisherigen Direktlinks
- [ ] Navigation auf echten Geräten mit eingeloggtem Konto und Adminrechten abnehmen
- [ ] Kompakte Sticky-Navigation, Such- und Filterleisten sowie Item-Spalten erhalten/optimieren
- [ ] Öffentliche Oberfläche von technischen Admin-Daten trennen
- [ ] Item-Suche zunächst aus BiS-Daten, zusätzlichen Katalog erst bei gezielter Suche laden
- [ ] Alphabetische Klassen-/Spec-Dropdowns; Mobil- und Desktop-Regressionen
- [ ] Vollständige deutsche/englische Lokalisierung
- [ ] Fortlaufend ROADMAP.md, PROGRESS.md und öffentliche Statusansicht aktualisieren
