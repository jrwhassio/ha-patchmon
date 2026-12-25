# V0.2.0-beta.2 – Testversion

Diese Vorabversion ist für eine getrennte HA-Testinstallation bestimmt. V0.1.1 bleibt die produktive Basis. Keine produktive Ausführung ohne Abnahme.

## API-Vertrag und Entscheidungen

PatchMon 2.1.8: [Trigger und Preview](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/handler/patching.go), [Paketliste](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/handler/packages.go), [hostbezogene Klassifikation](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/store/packages_list_sql.go), [Berechtigungen](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/server/router.go).

- PatchMon besitzt keine verifizierte wöchentliche Startregel. HA berechnet den nächsten Termin und legt reguläre Aufträge frühestens 10 Minuten und spätestens 30 Sekunden vor diesem Termin an. Die API-Vorschau muss exakt übereinstimmen. Wenn HA das Vorlaufintervall verpasst, wird auf den nächsten Termin gewartet; keine nachträgliche sofortige Ausführung. Zwischen Vorschau und Trigger ist ein Rest-Rennen bei externen Richtlinienänderungen möglich; die zurückgelieferte Startzeit wird geprüft, bei Abweichung bleibt der Auftrag gesperrt und erfordert Prüfung. Bereits angenommene Aufträge werden nicht automatisch gestoppt.
- Die PatchMon-Organisationszeitzone muss mit der ausgewählten IANA-Zeitzone übereinstimmen. Uneindeutige oder nicht existierende DST-Termine werden ausgelassen. Systemuhren müssen synchron sein.
- Bei Sofortmodus werden nur die anhand der hostbezogenen Paketliste explizit als Sicherheitsupdate klassifizierten, patchbaren APT-Pakete (maximal 100 je Auftrag) per patch_package mit schedule_override=immediate ausgewählt. Fehlende, unklare oder abweichende Inventardaten verhindern die Ausführung. Notwendige Paketabhängigkeiten bleiben Aufgabe des Paketmanagers; Paketversionen sind nicht festgeschrieben. Ein selektiver Auftrag ist keine Garantie für eine ausschließlich aus dem Security-Repository bezogene Installation. Dies ist vor Produktivfreigabe auf einem echten Testhost zu prüfen.
- Zusätzliche Berechtigung für Sofortmodus: can_view_packages (neben can_view_hosts und can_manage_patching). Beide PatchMon-Module müssen verfügbar sein. Keine Lizenzprüfung wird umgangen.
- Nach einem bestätigten erfolgreichen selektiven Auftrag wird die Sperre erst mit einer neueren Meldung ohne Sicherheitsupdates aufgehoben; reguläre Restupdates warten anschließend auf den Wochenplan. Ein fehlgeschlagener historischer Auftrag mit aktueller sauberer Meldung wird als bereinigt, aber gesperrt angezeigt. Ein unbekannter Auftrag bleibt gesperrt. Kein ungeprüfter Retry.
- Kein bestätigter Reboot-Endpunkt im Router von 2.1.8; weiterhin Anzeige des Neustartbedarfs. Keine Neustartautomatik enthalten.

## Einrichtung

1. Backup der HA-Testinstallation erstellen. Installationsdateien aus diesem Entwicklungsbranch übernehmen und HA neu starten. Bestehende Gerätezuordnungen und gespeicherte Sperren werden beibehalten.
2. In der Geräteoberfläche gemäß [Bedienung der Geräteoberfläche](V02_BEDIENUNG.md) konfigurieren. Alternativ in Entwicklerwerkzeuge → Aktionen `patchmon.configure_weekly` auswählen. Beispiel: [Wochenplan](../examples/wochenplan.yaml). Wochentage 0–6 (Montag–Sonntag), lokale Uhrzeit und IANA-Zeitzone angeben. Sicherheitsregel window (Standard) oder immediate.
3. PatchMon-Richtlinie und nächsten Start in HA prüfen. Die Änderung deaktiviert die Automatik; diese erst bewusst nach Prüfung aktivieren. Vorhandene Aufträge bleiben bestehen. Änderungen über die Geräteoberfläche erzeugen einen lokalen Entwurf. Ein explizites Übernehmen ist erforderlich. Alternativ configure_weekly verwenden.
4. [Serverkarte](../examples/serverkarte.yaml) mit eigenen Entity-IDs als manuelle Karte hinzufügen.
5. [Alarm-Blueprint](../blueprints/automation/patchmon_status.yaml) importieren; je Host eigenen Input-Boolean-Helfer als Alarmmerker anlegen. Alarm- und Entwarnungsaktionen frei wählen. Fehlzustände werden pro gesetztem Merker einmal gemeldet; kurze unbekannte/nicht verfügbare Zustände lösen nach 10 Minuten aus. Ein HA-Neustart startet die Wartezeit erneut.

## Abnahme vor produktivem Einsatz

Automatisierte Tests (Planner, API und HA-Testinstanz mit simulierter PatchMon-Gegenseite) und realer isolierter PatchMon-/Agent-Test sind getrennte Nachweise. Insbesondere Paketabhängigkeiten, eingeschränkte Rolle, tatsächliche HA-Oberfläche, Alarmzustellung, Sommerzeit und Rückfall auf V0.1.1 prüfen. Beim Rücksprung werden Wochenregeln nicht von 0.1.1 interpretiert: Die aktuelle Testversion speichert sie separat und hält die alten Felder für die Automatik ausgeschaltet. Bestehende Auftragssperren bleiben erhalten. Vor einem Rücksprung dennoch alle Automatikschalter ausschalten, aktive und geplante PatchMon-Aufträge prüfen, HA sichern, in HACS V0.1.1 auswählen und HA neu starten. Für Server mit Wochenplan muss in V0.1.1 eine tägliche Planung ausdrücklich neu gesetzt werden, bevor die Automatik wieder aktiviert wird. Ein bestehender täglicher Plan bleibt unverändert. Keine Integration löschen und keine gespeicherten Sperren ungeprüft zurücksetzen.

Automatisierte Testnachweise siehe [GitHub Actions](https://github.com/jrwhassio/ha-patchmon/actions). Die neue Oberfläche wird über native HA-Entitäten und deren Aktionen in HA-Core-Testinstanzen geprüft. Kein echter PatchMon-Agentlauf lokal.
