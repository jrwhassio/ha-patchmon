# Roadmap V0.2 – PatchMon Community für Home Assistant

Stand: 25.12.2026 · Zielversion: 0.2.0 · Status: beta.2 in Entwicklung; produktive Praxisabnahme offen.

## Ziel und Ausgangspunkt

V0.2 soll Patchzustände verständlicher darstellen und die Zeitplanung um eindeutige Ortszeiten und einen Wochenplan für reguläre Updates erweitern. Sicherheitsupdates sollen je Server wahlweise sofort oder im nächsten Wartungsfenster ausgeführt werden. Eine Serverübersicht und konfigurierbare Alarmierung sollen den Betrieb erleichtern.

Basis ist V0.1.1 auf `main`, Commit `3360a534ec5ed6f751c6684aa420e265cbacbea0` vom 04.12.2026. Diese Roadmap beschreibt geplante Arbeit, keine bereits verfügbaren Funktionen. Termine werden nach der technischen Klärung festgelegt. Eine Roadmap ist keine Freigabe für produktive Patchläufe oder Neustarts.

Bereits vorhanden und zu erhalten:

- Server- und Updateüberwachung, Neustartbedarf, manuelle und je Server ausdrücklich aktivierte automatische Auftragserstellung.
- Persistente Auftragssperre gegen doppelte Übermittlung sowie kontrolliertes manuelles Zurücksetzen.
- Weiterlaufende Überwachung bei HTTP 404 für einen historischen Auftrag.
- Neutrales Symbol, Marketplace-/HACS-Metadaten und Installation über Repository-Link.
- Laut Changelog 52 erfolgreiche automatisierte Tests mit simulierten PatchMon-Antworten; HA 2026.11.0 und 2026.12.0 berücksichtigt. Dies ist kein neu durchgeführter Test.
- API-Grundlage PatchMon 2.1.8; andere Versionen benötigen einen eigenen Nachweis.

## Priorisierter Umfang

P1 = Voraussetzung für die Freigabe, P2 = geplanter Funktionsumfang, P3 = technische Prüfung oder späterer Ausbau. Die Tabelle bleibt die verbindliche Roadmap; Testnachweise und Praxisabnahme werden getrennt geführt.

| ID | Priorität | Aufgabe | Ergebnis / Abnahmekriterium | Voraussetzung |
|---|---|---|---|---|
| V02-01 | P1 | Patchstatus und Auftragssperre nachvollziehbar darstellen | Aktueller Hostzustand, historisches Auftragsergebnis und Sperrgrund sind getrennt erkennbar. Ein manuell behobener Fehler mit aktuell null Updates erscheint nicht als neuer fehlgeschlagener Lauf. Der historische Fehler bleibt nachvollziehbar. | Keine |
| V02-02 | P1 | Sicheren Abgleich und Wiederholungsversuch konzipieren und umsetzen | Fälle completed, failed, 404, Timeout/uncertain, Restupdates und manuelle Behebung sind spezifiziert und getestet. Kein Entsperren allein wegen null Updates oder verstrichener Zeit. Aktive/geplante Aufträge verhindern Reset; unklare Ergebnisse erfordern bewusste Prüfung. Keine automatischen Endlosschleifen. | V02-01 |
| V02-03 | P1 | Zeitzonen und nächsten Start eindeutig machen | Gewählte Zeitzone und nächster wirksamer Start sind sichtbar. HA-Zeitzone, PatchMon-Interpretation und das Feld fixed_time_utc sind anhand der unterstützten API geklärt. Europe/Berlin einschließlich Sommer-/Winterzeit, ungültiger und doppelt vorkommender Ortszeiten ist getestet. | API-/Scheduler-Prüfung |
| V02-04 | P2 | Wochenplan für reguläre Updates je Server | Wochentage und Startzeit, z. B. Montag/Freitag um 23:00 Uhr, sind auswählbar. Reguläre Updates werden zum nächsten zulässigen Termin geplant. Außerhalb des Wochenplans darf nur eine ausdrücklich aktivierte Sofortregel für Sicherheitsupdates greifen. Wochenwechsel, Neustart, verpasster Termin und Planänderungen sind getestet; der nächste Start wird angezeigt. | V02-02, V02-03 |
| V02-05 | P2 | Serverkarten und Übersichts-Dashboard | Mitgelieferte Lovelace-Beispiele mit HA-Standardkarten zeigen Updates, Sicherheitsupdates, Erreichbarkeit, Datenalter, Auftrag, Sperrgrund, nächsten Start und Neustartbedarf. Vorhandene Dashboards werden nicht überschrieben; Browserprüfung dokumentiert. | V02-01, V02-03 |
| V02-06 | P2 | Alarmierung als konfigurierbares HA-Blueprint | Fehlgeschlagener Auftrag, unklarer/gesperrter Zustand und länger anhaltender Überwachungsausfall sind auswählbar. Aktionen sind frei konfigurierbar. Wiederholte Abrufe erzeugen keine Meldungsflut; Entwarnung und Neustartverhalten sind getestet. Keine feste Bindung an einen Nachrichtendienst. | V02-01, V02-02 |
| V02-07 | P1 | Eingeschränkten Benutzer praktisch prüfen | can_view_hosts und can_manage_patching als Ausgangspunkt gegen die Zielinstallation prüfen. Lesen, Richtlinien, Aufträge und fehlende Rechte testen; notwendige zusätzliche Rechte und Modulvoraussetzungen dokumentieren. Keine pauschale Superadmin-Anforderung. | Testumgebung |
| V02-08 | P1 | Migration und Regression absichern | Upgrade von 0.1.1 erhält Geräte-/Entitätszuordnungen, Pläne, Opt-in und Sperren. Neue Einstellungen erhalten dokumentierte kompatible Standardwerte. Reload, Verbindungsfehler, 401/403/404, Neustart und parallele Aufrufe sind geprüft. | V02-01 bis V02-04 |
| V02-09 | P1 | Dokumentation und Veröffentlichung vorbereiten | README, Anleitung, Aktionen, Übersetzungen und Changelog stimmen überein. Alte Versions-/Testangaben werden bereinigt, tatsächliche Testergebnisse getrennt dokumentiert. Version 0.2.0 und Release erst nach Abnahme. | Abgenommener Umfang |
| V02-10 | P3 | Bedarfsgerechten Neustart technisch prüfen | Unterstützten Endpunkt, Rechte, Bedarfserkennung, Zeitplanung und Rückmeldung prüfen. Entscheidung dokumentieren; kein versprochener Reboot ohne bestätigte API-Unterstützung. | API-Prüfung, V02-03 |
| V02-12 | P2 | Native Oberfläche für alle Planungsparameter | Pro Server Planungsart, Uhrzeit, Tage, Zeitzone, Sicherheitsmodus, Verzögerung und Automatik über HA-Entitäten; Entwurf, Übernahme, Fehlerstatus und Rücksprungschutz. | V02-04, V02-08, V02-11 |
| V02-11 | P2 | Sicherheitsupdates sofort oder im nächsten Wartungsfenster | Je Server ist die Sicherheitsupdate-Regel auswählbar: sofort nach Erkennung oder im nächsten zulässigen Wartungsfenster des Wochenplans. Updateklassifikation, selektive Ausführung und API-Unterstützung sind vor Umsetzung nachgewiesen. Unbekannte Klassifikation führt zu einem Prüfhinweis; keine stillschweigende Sofortausführung aller Updates. Aktive/geplante Aufträge und persistente Sperren werden berücksichtigt. | V02-02, V02-03, V02-04, API-Prüfung |

## Technische Entscheidungen vor dem Funktionsausbau

### Auftragssperre und Status

V0.1.1 entsperrt automatisch erst nach einem erfolgreichen abgeschlossenen Auftrag und einer neueren, aktuellen Hostmeldung mit null Updates. Nach Fehlern oder unklarem Ausgang bleibt die Sperre bestehen. Dieses Verhalten schützt vor doppelten Aufträgen.

Für V0.2 ist eine Zustandsmatrix zu erstellen: beobachteter Auftrag, Aktualität der Hostmeldung, Updates, Sperre und zulässige Benutzeraktion. Eine aktuelle Meldung mit null Updates darf einen historischen Fehler als behoben kennzeichnen, beweist aber allein weder den Erfolg des alten Auftrags noch das Ausbleiben einer noch anstehenden Ausführung. Historie, aktuelle Bewertung und Wiederfreigabe sind deshalb getrennt zu behandeln. Fehlermeldungen nach erfolgreicher Konfigurationsänderung müssen ihrem tatsächlichen Bezug entsprechen.

### Wochentage und Planänderungen

Zuerst prüfen, welche Regeln PatchMon 2.1.8 tatsächlich ausführen kann. Eine reine Prüfung des Wochentags beim Absenden reicht nicht: Ein am erlaubten Tag erzeugter Auftrag könnte am Folgetag starten. Maßgeblich ist der geplante Ausführungszeitpunkt.

Die Umsetzung muss mit Preview und realem Auftragszeitpunkt geprüft werden. Falls die API keine sichere Umsetzung erlaubt, wird die Funktion ausdrücklich zurückgestellt oder der unterstützte Umfang vor Implementierung neu festgelegt. Bestehende Aufträge werden durch Zeitänderungen oder Abschalten der Automatik nicht stillschweigend verschoben oder storniert. Dieses Verhalten muss in der Oberfläche klar sein.

Ein verbindliches Fensterende oder das Abbrechen laufender Updates gehört nicht zum zugesagten Umfang.

### Reguläre Updates und Sicherheitsupdates

Die gewünschte Regel wird pro Server festgelegt:

| Updateart / Einstellung | Gewünschtes Verhalten |
|---|---|
| Reguläre Updates | Ausführung nach Wochenplan am nächsten gewählten Wochentag zur gewählten Startzeit. |
| Sicherheitsupdates: sofort | Nach Erkennung und erfolgreicher Prüfung schnellstmöglich ausführen, auch außerhalb des regulären Wochenplans. Die Ausnahme muss ausdrücklich aktiviert sein. |
| Sicherheitsupdates: nächstes Wartungsfenster | Sicherheitsupdates bis zum nächsten zulässigen Start des Wochenplans zurückstellen. |

„Sofort“ bedeutet nach der nächsten erfolgreichen Erkennung und Prüfung, nicht garantierte Echtzeit. Die bestehende Überwachung fragt alle fünf Minuten ab; Verzögerungen und Nichterreichbarkeit müssen sichtbar bleiben. „Wartungsfenster“ bezeichnet in diesem Umfang die zulässigen Starttermine; ein hartes Fensterende wird dadurch nicht zugesagt.

Vor der Umsetzung prüfen, ob PatchMon die Sicherheitsklassifikation zuverlässig liefert und selektive Sicherheitsupdates tatsächlich ausführen kann. V0.1.1 erstellt Aufträge vom Typ patch_all; eine Sicherheitsupdate-Anzahl allein beweist keine selektive Ausführung. Ein Sofortlauf darf nicht unbemerkt reguläre Updates mit installieren. Erforderliche Paketabhängigkeiten und deren Behandlung sind zu dokumentieren. Fehlt die notwendige API-Unterstützung, bleibt die gewünschte Funktion offen und die Einschränkung wird angezeigt; kein stiller Ersatz durch patch_all.

Die Abstimmung mit bereits geplanten regulären Aufträgen ist Teil der Umsetzung: keine parallelen oder doppelten Läufe, kein blindes Zurücksetzen einer Sperre und kein stilles Stornieren oder Vorziehen bestehender Aufträge. Bei Konflikten den konkreten Grund und den nächsten zulässigen Schritt anzeigen. Eine Umstellung der Regel darf keine unbeabsichtigte sofortige Ausführung auslösen. Bei Migration bleibt die bisherige Planung erhalten; die Sofortausnahme ist standardmäßig aus.

### Neustarts

Die Machbarkeitsprüfung gehört zur Roadmap; eine ausführende Neustartfunktion bleibt bedingt. Bei bestätigter Unterstützung braucht sie eigenes Opt-in je Server, Startzeitprüfung, Schutz vor Wiederholungen und eine Rückmeldung über die erneute Erreichbarkeit. Ohne bestätigte API bleibt es beim Sensor „Neustart erforderlich“. Kein Ersatz durch ungeprüfte SSH-/Shell-Befehle.

## Meilensteine

| Meilenstein | Inhalt | Abschlussnachweis |
|---|---|---|
| M1 – Verhalten festlegen | Statusmatrix, API-/Zeitzonenprüfung, Wochenplan, Prüfung selektiver Sicherheitsupdates, Reboot-Entscheidung | Dokumentierte Fälle, Grenzen und technische Entscheidungen |
| M2 – Kern stabilisieren | V02-01, V02-02, V02-03 und V02-07 | Automatisierte Regression und Berechtigungstest |
| M3 – Bedienung erweitern | V02-04, V02-05, V02-06 und V02-11 | Tests der Planung, Browserprüfung, Alarm-/Entwarnungstest |
| M4 – Vorabversion abnehmen | Migration, Ausfälle, ausgewählte Testserver | Protokoll mit Versionen, Zeiten, Ergebnissen und offenen Fehlern |
| M5 – V0.2.0 veröffentlichen | Dokumentation, Versionsstand und Release | Kernumfang bestanden; offene bedingte Punkte ausdrücklich ausgewiesen |

Reihenfolge: M1 → M2 → M3 → M4 → M5. Für einen kleineren Releaseumfang werden Verschiebungen ausdrücklich dokumentiert.

## Test- und Freigabekriterien

- [ ] Zustandsmatrix für erfolgreiche, fehlgeschlagene, fehlende und unklare Aufträge umgesetzt.
- [ ] Kein Doppelauftrag nach Timeout, parallelem Aufruf, Reload oder HA-Neustart.
- [ ] Manuelle Behebung korrekt angezeigt; historischer Fehler und Sperre nachvollziehbar.
- [ ] Sommer-/Winterzeit, Wochenwechsel und ausgeschlossene Wochentage getestet.
- [ ] Reguläre Updates werden nach Wochenplan ausgeführt; Sicherheitsupdates folgen je Server der gewählten Sofort- oder Wartungsfensterregel.
- [ ] Selektive Sicherheitsupdates und erforderliche Abhängigkeiten geprüft; keine unbemerkte Sofortinstallation aller Updates.
- [ ] Gemischte Updatebestände, unbekannte Klassifikation, fehlende API-Unterstützung sowie Konflikte mit geplanten/aktiven Aufträgen getestet.
- [ ] Migration aktiviert keine Sofortausnahme; Regeländerungen und Wiederanlauf erzeugen keine unbeabsichtigten Aufträge.
- [ ] Bereits geplante Aufträge bei geänderter Zeit oder deaktivierter Automatik korrekt erklärt.
- [ ] Eingeschränkter Benutzer funktioniert; fehlende Berechtigungen verständlich gemeldet.
- [ ] Migration erhält Identitäten, Einstellungen und persistente Sperren.
- [ ] Automatisierte Tests und Codeprüfung auf der dokumentierten HA-/Python-Matrix bestanden; bestehende HA-2026.11-/2026.12-Abdeckung erhalten oder Änderung begründet.
- [ ] Dashboard im Browser und Alarmierung einschließlich Entwarnung geprüft.
- [ ] Kontrollierter echter Patchlauf auf einem ausdrücklich freigegebenen Testserver dokumentiert; simulierte Tests separat ausgewiesen.
- [ ] Backup und Rückfall auf 0.1.1 einschließlich lokaler Zustandsdaten vorbereitet; bestehende PatchMon-Aufträge bleiben beim Rückfall berücksichtigt.
- [ ] README, Anleitung, Changelog, Aktionen und Übersetzungen aktualisiert.
- [ ] Keine offenen Fehler mit Risiko doppelter/unbeabsichtigter Ausführung.
- [ ] Produktive Einführung separat freigegeben und bestätigt.

Eine Aufgabe gilt erst mit nachvollziehbarem Nachweis und Abschlussbestätigung als erledigt. Geplant, implementiert, automatisiert getestet und praktisch abgenommen sind getrennte Zustände.

## Späteres Backlog

- Weitere PatchMon-Endpunkte und Anwendungsupdates anhand bestätigter API-Unterstützung bewerten.
- Windows-Autopatching prüfen; derzeit kein zugesagter Umfang.
- Aufnahme in den allgemeinen Marketplace-/HACS-Katalog prüfen.
- Übernahme einer manuellen Installation in die Marketplace-Verwaltung praktisch testen.
- Nutzung und Downloads nur anhand tatsächlich verfügbarer Messdaten auswerten.
- Einmaliges Ausführungsdatum und freie Paketauswahl gesondert bewerten. Die gezielte Sicherheitsupdate-Regel wird unter V02-11 in V0.2 behandelt.

## Betriebsaufgaben außerhalb des Integrationsreleases

Weitere Hosts in Autopatch aufnehmen und deren Opt-in, Zeitplan, Backup sowie ersten Lauf prüfen. Diese Betriebsaufgaben erfordern kein neues Integrationsrelease und werden separat abgenommen.

## Referenzen

- [README – aktueller Funktionsumfang](README.md)
- [Changelog – bisherige Nachweise](CHANGELOG.md)
- [Bedienungsanleitung](docs/ANLEITUNG.md)
- [Planungslogik als Ausgangspunkt](custom_components/patchmon/engine.py)
