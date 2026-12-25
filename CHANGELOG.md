# Versionshinweise

## 0.2.0-beta.2 – Geräteoberfläche

- Native HA-Konfiguration direkt je Server: Planungsart (Wochenplan, täglich, Verzögerung), Uhrzeit, sieben Wochentage, Zeitzone, Sicherheitsstrategie und Verzögerung.
- Lokaler persistenter Entwurf, explizite Übernahme und Verwerfen, Planstatus mit Fehlerhinweisen. Änderungen deaktivieren Autopatch; kein Patchauftrag durch Übernahme. Aktive/geplante Aufträge verhindern die Übernahme.
- Schreibfehler und unvollständige PatchMon-Richtlinienänderungen sperren neue Aufträge bis zur erfolgreichen erneuten Übernahme. Bestehende Auftragssperren werden nicht entfernt.
- Bestehende Geräte/Entitäten und die Aktionen bleiben erhalten. Die bisherige Patchstart-Textentität bearbeitet nun einen Entwurf; eine Übernahme ist erforderlich. Keine automatische Dashboard-Änderung.
- Rollback zu beta.1 oder 0.1.1 bleibt möglich. Reale PatchMon-/Agent-Praxisabnahme und verifizierte Neustartsteuerung weiter offen.

## 0.2.0-beta.1 – Testversion

- Wochenplan mit Wochentagen und IANA-Zeitzone, Vorschauprüfung vor Auftragserstellung.
- Sicherheitsupdate-Regel: im Wartungsfenster oder sofort über explizit klassifizierte APT-Pakete.
- Historischer Auftrag, aktueller Hostzustand und Sperrgrund getrennt sichtbar; sichere Wiederfreigabe nach erfolgreichem selektivem Lauf.
- HA-Serverkartenbeispiel und Alarm-Blueprint; keine automatische Dashboard-Änderung.
- Praxisabnahme und Neustartfunktion offen. Keine Freigabe für Produktion.

## Kompatibilitätsprüfung – 04.12.2026

PatchMon Community 0.1.1 wurde mit Home Assistant Core 2026.12.0 unter Python 3.14 getestet: 52 Tests erfolgreich. Kein Laufzeit-Codeupdate erforderlich. Die Tests umfassen zusätzlich den Erhalt von Geräte- und Entitätszuordnungen beim Benutzerwechsel, Wiederherstellung nach Verbindungsfehlern und Neuladen mit einem nicht gefundenen historischen Patchauftrag bei erhaltener Auftragssperre. Der GitHub-Testworkflow prüft künftig HA 2026.11.0 und 2026.12.0. Tests verwenden simulierte PatchMon-Antworten; kein produktiver Patchlauf und kein Browser-Dashboardtest.

## 0.1.1 – 30.11.2026

Ein gespeicherter Patchauftrag, der von PatchMon mit HTTP 404 beantwortet wird, blockiert nicht mehr den Start und die Überwachung. Die Auftragssperre bleibt erhalten, damit kein doppelter Patchauftrag entsteht. Der betroffene Server zeigt einen Prüfhinweis im Patchstatus. Andere API-Fehler werden weiterhin gemeldet.

### Aktualisierung und Prüfung

- Bestehende Installation über HACS erneut aus dem Branch `main` herunterladen und Home Assistant vollständig neu starten. Eine Neueinrichtung ist nicht erforderlich.
- Einstellungen, Gerätezuordnungen und gespeicherte Auftragssperren bleiben erhalten.
- Den Prüfhinweis bei einem nicht gefundenen Auftrag in PatchMon untersuchen. Die Auftragssperre erst nach bewusster Prüfung manuell zurücksetzen.
- 49 automatisierte Tests sowie die Codeprüfung erfolgreich; erfolgreicher Start nach Installation der Korrektur auf einem produktiven Home Assistant vom Anwender bestätigt.

## 0.1.0

Erste Version mit Server- und Updateüberwachung, fester Patchzeit beziehungsweise Verzögerung, manueller Auftragserstellung und Automatik je Server. Enthält dauerhafte Auftragssperre, Benutzeroberfläche zur Einrichtung und deutsche Anleitung.

Für die Erstveröffentlichung werden das neutrale Server-Schild-Symbol ohne PatchMon-Schriftzug, eine ausdrücklich inoffizielle Projektbeschreibung sowie Marketplace-Metadaten und ein Testworkflow mitgeliefert. Der Funktionsstand bleibt unverändert.

Testbasis: Home Assistant 2026.11.0, API-Vertrag PatchMon 2.1.8. Bekannte Einschränkungen sind in der README aufgeführt.
