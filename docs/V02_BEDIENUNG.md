# V0.2.0-beta.2 – Bedienung ohne Entwicklerwerkzeuge

## Installation

In HACS die Vorabversion v0.2.0-beta.2 wählen und Home Assistant neu starten.
Vorher Backup erstellen. Nicht die bestehende Integration löschen. V0.1.1 bleibt
stabile Rücksprungversion; beta.1 bleibt ebenfalls als Release erhalten.

## Einstellungen direkt pro Server

**Einstellungen → Geräte & Dienste → PatchMon Community → Geräte → gewünschten
Server öffnen.** Die Einstellungen liegen im Abschnitt **Konfiguration**,
Überwachung und Patchstatus bei den Sensoren, Automatik und manuelle Aktionen bei
den Steuerelementen. Es sind native HA-Entitäten; keine zusätzliche Karte oder
JavaScript-Installation erforderlich.

| Einstellung | Auswahl |
|---|---|
| Planungsart (Entwurf) | Wochenplan, Täglich oder Verzögerung |
| Patchstart HH:MM (Entwurf) | Ortszeit in PatchMon, z. B. 23:00 |
| Wochenplan Montag bis Sonntag (Entwurf) | Gewünschte Tage einzeln aktivieren, mindestens einen |
| Zeitzone Wochenplan (Entwurf) | IANA-Zeitzone, z. B. Europe/Berlin; mit PatchMon abgleichen |
| Sicherheitsupdates (Entwurf) | Nächstes Wartungsfenster oder Sofort (nur Sicherheitspakete) |
| Verzögerung (Entwurf) | 1–10080 Minuten; nur im verzögerten Modus |
| Patchplan übernehmen | Nach Prüfung ausdrücklich in PatchMon speichern; kein Patchlauf |
| Entwurf verwerfen | Lokale Änderungen verwerfen; schaltet die Automatik nicht wieder ein |
| Planstatus | Kein Plan, Entwurf, Übernommen oder Prüfhinweis bei Fehlern |

Nicht benötigte Eingaben sind je nach Planungsart nicht verfügbar.
Die Sofortregel gilt ausschließlich für den Wochenplan und geeignete APT-Hosts.
'Wartungsfenster' ist weiterhin ein erlaubter Starttermin, kein garantiertes Ende.

### Beispiel Montag und Freitag, 23 Uhr

1. Planungsart auf **Wochenplan** setzen.
2. Patchstart **23:00** eintragen, Montag und Freitag einschalten.
3. Zeitzone **Europe/Berlin** mit PatchMon vergleichen.
4. Sicherheitsregel auswählen.
5. **Patchplan übernehmen** drücken.
6. Planstatus **Übernommen**, den nächsten Patchstart und die PatchMon-Richtlinie
   kontrollieren.
7. Erst nach Freigabe am Testserver **Automatisch Patchauftrag erstellen** aktivieren.

Bearbeiten speichert die Änderungen als lokalen Entwurf und schaltet die
Automatik ab. Solange ein Entwurf vorliegt, sind neue Aufträge und das
Wiedereinschalten der Automatik blockiert. Ein schon angenommener Auftrag wird
weder verschoben noch storniert. Ein aktiver/geplanter Auftrag verhindert die
Übernahme einer neuen Richtlinie. Ein bereits ausgelöster Auftrag, der zeitgleich
mit einer Änderung eintrifft, kann weiterlaufen; in PatchMon prüfen.

Bei einem Schreibfehler die im Planstatus ausgewiesenen Attribute (Fehler,
angewandter Plan und Entwurf) ansehen. Nach einem möglicherweise unvollständigen
Schreibvorgang muss die Richtlinie erneut erfolgreich übernommen werden, auch
wenn der Entwurf verworfen wird. Auftragssperren werden nicht automatisch durch
Planänderungen gelöscht. Die Schaltfläche **Auftragssperre zurücksetzen** ist
weiterhin aus Sicherheitsgründen standardmäßig deaktiviert und kann in den
HA-Entitätseinstellungen aktiviert werden; vorher Automatik ausschalten und den
tatsächlichen PatchMon-Auftragszustand prüfen.

## Dashboard

Über **Dashboard bearbeiten → Karte hinzufügen → Entitäten** können die
vorhandenen Entitäten des gewünschten Servers ausgewählt werden.
Die voreingestellte Geräteoberfläche funktioniert bereits ohne Dashboard.
Optional: [Überwachungskarte](../examples/serverkarte.yaml) und
[Konfigurationskarte](../examples/server-konfiguration.yaml) verwenden.
Die Beispiel-IDs durch die eigenen IDs ersetzen; bei bestehenden Installationen
bleibt insbesondere die alte ID der Patchstart-Textentität erhalten.
Die Alarmierung lässt sich über den [Blueprint](../blueprints/automation/patchmon_status.yaml)
und HA-Automationen im UI einrichten.

## Upgrade und Rückfall

Vorhandene Pläne, Autopatch-Opt-in und Auftragssperren bleiben bei der Installation
unverändert. Erst Bearbeitung eines Plans deaktiviert Autopatch. Die bisherige
Patchstart-Textentität behält ihre eindeutige ID, arbeitet aber jetzt als Entwurf.
Vorhandene Automationen, die text.set_value verwenden, müssen zur wirksamen
Planübernahme ergänzt oder auf die bisherige PatchMon-Aktion umgestellt werden.
Direkte Plan-Aktionen übernehmen sofort, deaktivieren aber ebenfalls die Automatik.

Vor Rückfall alle Automatikschalter ausschalten, bestehende Aufträge und
PatchMon-Richtlinien prüfen, insbesondere nach Schreibfehlern. Entwürfe werden
von älteren Versionen nicht ausgewertet; ein Wochenplan bleibt getrennt von
Legacy-Feldern und wird nicht automatisch in einen täglichen Plan umgedeutet.
Backup erstellen, gewünschtes Release in HACS wählen, HA neu starten. Niemals
zum Rückfall die Integration löschen. Prüfen, ob ein Legacy-Plan neu angelegt
werden muss, und Autopatch erst anschließend bewusst wieder aktivieren.

## Grenzen

Die native HA-Geräteoberfläche und Entitätsaktionen können mit einer simulierten
PatchMon-Gegenseite automatisiert getestet werden. Ein erfolgreicher Test
ersetzt keinen echten Paket-/Agentlauf inklusive Abhängigkeiten und begrenzter
Benutzerrechte. Reboot bleibt Anzeige, keine Neustartsteuerung.
