# Versionshinweise

## 0.1.1

Ein gespeicherter Patchauftrag, der von PatchMon mit HTTP 404 beantwortet wird, blockiert nicht mehr den Start und die Überwachung. Die Auftragssperre bleibt erhalten, damit kein doppelter Patchauftrag entsteht. Der betroffene Server zeigt einen Prüfhinweis im Patchstatus. Andere API-Fehler werden weiterhin gemeldet.

## 0.1.0

Erste Version mit Server- und Updateüberwachung, fester Patchzeit beziehungsweise Verzögerung, manueller Auftragserstellung und Automatik je Server. Enthält dauerhafte Auftragssperre, Benutzeroberfläche zur Einrichtung und deutsche Anleitung.

Für die Erstveröffentlichung werden das neutrale Server-Schild-Symbol ohne PatchMon-Schriftzug, eine ausdrücklich inoffizielle Projektbeschreibung sowie Marketplace-Metadaten und ein Testworkflow mitgeliefert. Der Funktionsstand bleibt unverändert.

Testbasis: Home Assistant 2026.11.0, API-Vertrag PatchMon 2.1.8. Bekannte Einschränkungen sind in der README aufgeführt.
