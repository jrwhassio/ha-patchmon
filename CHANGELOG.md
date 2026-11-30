# Versionshinweise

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
