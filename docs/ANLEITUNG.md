# PatchMon für Home Assistant

> Für V0.2.0-beta.2 gilt die aktualisierte [Bedienungsanleitung für die Geräteoberfläche](V02_BEDIENUNG.md). Die folgenden historischen Informationen beschreiben V0.1.0; insbesondere wird das Zeitfeld in beta.2 erst nach **Patchplan übernehmen** wirksam.

Version **0.1.0** · Zielsystem **Home Assistant 2026.11** · API-Vertrag **PatchMon 2.1.8**

Eigene Integration mit Einrichtung über die HA-Oberfläche. Sie überwacht Server und Paketupdates, legt PatchMon-Richtlinien an und erstellt dazu Patchaufträge. Alle Aufträge werden durch PatchMon und dessen Agenten ausgeführt. SSH und MQTT sind dafür nicht erforderlich.

## Schnellinstallation

1. ZIP entpacken.
2. Den enthaltenen Ordner `custom_components/patchmon` vollständig nach `/config/custom_components/patchmon` in Home Assistant kopieren. Die Datei `manifest.json` muss anschließend unmittelbar in diesem Ordner liegen. Den Ordner `custom_components` bei Bedarf anlegen.
3. Home Assistant **vollständig neu starten**.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → PatchMon** öffnen.
5. PatchMon-Adresse, lokalen Benutzernamen und Passwort eingeben. Die Adresse beispielsweise als `https://patchmon.example.org` angeben; ein vorhandenes Präfix wie `/patchmon` ist möglich. `/api/v1` wird bei Bedarf normalisiert.
6. TLS-Zertifikat normalerweise prüfen lassen. Eine Ausnahme kann gezielt für ein selbst signiertes Zertifikat eingerichtet werden.

Für die Übertragung des Ordners können beispielsweise Studio Code Server oder die Samba-Freigabe verwendet werden. Diese Anleitung beschreibt die manuelle Installation. Die Installation über den Marketplace ist in der README im Hauptverzeichnis beschrieben.

## Voraussetzungen

- PatchMon **2.1.8**. Die vorherige Gesprächsangabe 1.2.18 war eine Fehlinterpretation von „v218“. Wenn tatsächlich eine andere Version läuft, ist die Kompatibilität zuerst zu prüfen.
- PatchMon-Module **`patching` und `patching_policies`** müssen für die Installation verfügbar/aktiviert sein. Ohne sie scheitert die Einrichtung mit einem Berechtigungs-/Modulfehler.
- Lokaler PatchMon-Benutzer mit **`can_view_hosts`** und zum Schreiben **`can_manage_patching`**. Am besten einen eigenen Benutzer für HA verwenden.
- Die üblichen scoped Integration-API-Schlüssel reichen zum Erstellen von Patchaufträgen nicht aus. Deshalb meldet sich diese Version mit einem lokalen Benutzer an und verwendet dessen Zugriffstoken.
- Interaktive Zwei-Faktor-Anmeldung und SSO werden in dieser Version nicht unterstützt. Am normalen persönlichen Benutzer muss dafür nichts geändert werden.
- Home Assistant muss PatchMon über das Netzwerk erreichen können.

Die Integration überwacht alle in PatchMon sichtbaren Hosts. Das Erstellen von Patchaufträgen ist in dieser ersten Version auf **Debian, Ubuntu, Raspbian/Raspberry Pi OS und FreeBSD** begrenzt. Paketupdates innerhalb dieser Systeme werden unterstützt, Docker-Image-Updates und Betriebssystem-Versionsupgrades sind kein eigener Funktionsumfang dieser Integration.

## Erste Nutzung: einen Testserver einrichten

1. In der Integration das Gerät des gewünschten Servers öffnen.
2. Unter Konfiguration das Feld **„Patchstart HH:MM (PatchMon-Zeitzone)“** setzen, beispielsweise `03:00`.
3. Dadurch wird in PatchMon eine eigene Richtlinie erzeugt und diesem Server direkt zugeordnet. Das Anlegen einer Zeitvorgabe allein löst keinen Patchlauf aus, solange die Automatik ausgeschaltet ist.
4. Die Richtlinie und die **Organisationszeitzone in PatchMon** kontrollieren. `03:00` bedeutet 03:00 Uhr in dieser Zeitzone. Home Assistants Zeitzone wird nicht automatisch übertragen.
5. Wenn Updates verfügbar sind, **„Patchauftrag erstellen“** drücken. Dies erstellt einen echten Auftrag für alle Paketupdates, ohne zusätzliche Freigaberunde. Bei eingeschaltetem PatchMon läuft dieser Auftrag anschließend auch weiter, wenn HA ausgeschaltet wird.
6. Den Auftrag in PatchMon kontrollieren. In HA erscheinen der aktive Status und der geplante Start.
7. Erst danach nach Wunsch **„Automatisch Patchauftrag erstellen“** für genau diesen Server einschalten.

Bei der Installation sind alle Automatikschalter ausgeschaltet. Abfragen erfolgen alle **5 Minuten**, zusätzlich über die Schaltfläche „Aktualisieren“. Der Onlinezustand stammt aus PatchMons Meldestatus; es wird kein eigener Ping gesendet.

## Zeitplanung: was tatsächlich gespeichert wird

| Einstellung | Verhalten in PatchMon |
|---|---|
| Feste Uhrzeit, z. B. `03:00` | Der Auftrag läuft beim nächsten Auftreten dieser Uhrzeit in PatchMons Organisationszeitzone. Ist die Zeit heute vorbei, ist der Start morgen. |
| Verzögerung, z. B. 45 Minuten | Ausführung 45 Minuten nach Auftragserstellung. |
| Bestehender Auftrag | Behält den bei Erstellung gespeicherten Zeitpunkt, auch wenn die Richtlinie später geändert wird. |
| Automatik in HA aus | Verhindert neue automatische Aufträge. Bereits angelegte Aufträge werden dadurch nicht storniert. |

**Kein verbindliches Fensterende:** PatchMon 2.1.8 bietet über diese Richtlinien einen Startzeitpunkt oder eine Verzögerung, aber kein hartes Wartungsfenster wie „zwischen 03:00 und 05:00“. Die Integration behauptet daher auch nicht, verspätete Ausführungen oder über 05:00 hinaus laufende Updates unterbinden zu können. Ebenfalls nicht enthalten sind Wochentagsregeln und ein einmaliges Datum.

Die Integration richtet keine regelmäßige Aufgabe innerhalb PatchMons ein. HA prüft auf Updates und stellt jeweils den benötigten Auftrag ein. PatchMon plant dessen Ausführung anhand der Richtlinie. Sommer-/Winterzeit wird durch PatchMons Scheduler behandelt.

Richtlinien heißen `Home Assistant <HA-Konfigurations-ID> <Host-ID>`. Eine andere direkt zugewiesene Richtlinie wird nicht überschrieben. In diesem Fall meldet HA einen Konflikt; die bestehende direkte Zuordnung muss in PatchMon bewusst entfernt werden. Gruppenrichtlinien werden durch die neue direkte HA-Zuordnung für diesen Host übersteuert. Eine an weitere Hosts oder Gruppen verteilte HA-Richtlinie wird nicht automatisch geändert.

## Entitäten je Server

| Typ | Name / Zweck |
|---|---|
| Sensor | Updates: verfügbare Paketupdates |
| Sensor | Sicherheitsupdates |
| Sensor | Letzte Meldung |
| Sensor | Patchstatus: aktive Aufträge und letzter verfolgter HA-Auftrag |
| Sensor | Geplanter Patchstart: nur für aktuell aktive/geplante Aufträge |
| Binärsensor | Erreichbar |
| Binärsensor | Updates verfügbar |
| Binärsensor | Neustart erforderlich |
| Text | Patchstart HH:MM (PatchMon-Zeitzone) |
| Schalter | Automatisch Patchauftrag erstellen |
| Schaltfläche | Patchauftrag erstellen |
| Schaltfläche | Aktualisieren |
| Schaltfläche | Auftragssperre zurücksetzen — standardmäßig deaktiviert |

Die genaue Entitäts-ID vergibt Home Assistant anhand des Gerätenamens. `host_id` und `config_entry_id` stehen in den Attributen der Entitäten. Neu hinzukommende Server werden beim nächsten Abruf erkannt. Entfernte Server werden nicht verfügbar; ihre Registry-Einträge werden nicht ungefragt gelöscht.

## HA-Aktionen und Automationen

Unter **Entwicklerwerkzeuge → Aktionen** stehen die folgenden Aktionen bereit. Die Verbindung lässt sich im Formular auswählen. Die PatchMon-Host-ID stammt aus den Entitätsattributen, nicht aus der HA-Geräte-ID.

### Feste Startzeit anlegen

```yaml
action: patchmon.configure_schedule
data:
  config_entry_id: "DEINE_HA_KONFIGURATIONS_ID"
  host_id: "DEINE_PATCHMON_HOST_UUID"
  fixed_time: "03:00"
```

### Verzögerung statt fester Uhrzeit

```yaml
action: patchmon.configure_schedule
data:
  config_entry_id: "DEINE_HA_KONFIGURATIONS_ID"
  host_id: "DEINE_PATCHMON_HOST_UUID"
  delay_minutes: 45
```

Genau eine Zeitoption angeben. Zulässige Verzögerung: 1 bis 10080 Minuten. Das Ändern der Zeitvorgabe bei eingeschalteter Automatik kann beim anschließenden Abruf direkt zur Erstellung eines Auftrags führen.

### Auftrag erstellen

```yaml
action: patchmon.create_patch
data:
  config_entry_id: "DEINE_HA_KONFIGURATIONS_ID"
  host_id: "DEINE_PATCHMON_HOST_UUID"
```

Diese Aktion liefert auf Wunsch eine Antwort mit `patch_run_id`, `job_id` und `run_at`. Der Auftrag wird nur erstellt, wenn der Host aktuell aktiv ist, Updates vorliegen, kein Identitätskonflikt und kein aktiver/geplanter Patchlauf bestehen und die wirksame Richtlinie zum HA-Plan passt. Ein sofortiger Patch ohne passende Zeitvorgabe wird nicht angeboten. Innerhalb von 30 Sekunden vor der ermittelten Startzeit wird der Auftrag zur Vermeidung einer Grenzsituation abgewiesen; später erneut versuchen.

## Schutz vor mehrfachen Aufträgen

Vor dem Absenden speichert HA eine Auftragssperre dauerhaft. Bei einem Timeout bleibt diese bestehen: Ein Timeout kann bedeuten, dass PatchMon den Auftrag bereits angenommen hat. Die Integration sendet ihn deshalb nicht blind erneut. Die Sperre und die Automatikschalter überleben einen Neustart bzw. das Wiederladen der Integration.

Nach einem erfolgreich abgeschlossenen Auftrag wird die Sperre erst automatisch aufgehoben, wenn PatchMon für diesen Host **0 Updates** und eine neue Meldung nach dem Abschlusszeitpunkt liefert. Bei Fehlern, unbekanntem Ergebnis oder verbleibenden Updates bleibt sie bestehen. Das vermeidet endlose Patchversuche; bei dauerhaft zurückgehaltenen Paketen kann ein manueller Eingriff erforderlich sein.

Für einen bewussten erneuten Versuch:

1. Automatik ausschalten.
2. Auftrag und Ergebnis in PatchMon prüfen. Eventuell noch geplante/aktive Aufträge dort klären.
3. Aktion `patchmon.reset_guard` mit denselben IDs ausführen. Bei noch aktiven Aufträgen wird das Zurücksetzen abgelehnt.
4. Auftrag erneut erstellen bzw. Automatik wieder einschalten.

Die Aktion ist auch als standardmäßig deaktivierte Schaltfläche vorhanden. Wird eine Sperre bei eingeschalteter Automatik zurückgesetzt, kann beim nächsten Abruf sofort ein neuer Auftrag angelegt werden.

Parallele Aufrufe innerhalb dieser Verbindung werden serialisiert. Zusätzlich besitzt PatchMon 2.1.8 einen serverseitigen Schutz gegen mehrere aktive Patchläufe auf demselben Host. Zeitplanung und Auftragserstellung sind mehrere API-Aufrufe; parallele Änderungen derselben Richtlinien direkt in PatchMon können dazwischen wirksam werden. Während der Erstellung die betreffenden Richtlinien daher nicht gleichzeitig bearbeiten.

## Neustarts, Entfernen und Zugangsdaten

Die Integration sendet **keine eigenen Neustartbefehle**. Der Sensor „Neustart erforderlich“ zeigt den PatchMon-Zustand an. Das Verhalten installierter Pakete und sonstiger bereits vorhandener Serverautomatisierung bleibt Sache des Servers.

Das Entfernen der HA-Integration entfernt die lokale Auftragssperre und Automatik-Einstellungen. Es löscht **keine Richtlinien oder Aufträge in PatchMon**. Diese bei Bedarf dort verwalten. Ein späteres Neueinrichten verwendet eine neue HA-Konfigurations-ID; alte direkte Richtlinienzuordnungen können dann als Konflikt gemeldet werden.

Zugangsdaten lassen sich über „Neu konfigurieren“ ändern. Einen anderen Server durch Entfernen und erneutes Hinzufügen einrichten. Bei einer abgelehnten Anmeldung startet HA die erneute Authentifizierung. Diagnosedaten enthalten keine URL, Passwörter, Zugriffstoken, Hostnamen oder Paketlisten.

## Teststand und Grenzen

Der Code wurde gegen den **Quellcode des PatchMon-Tags v2.1.8** abgeglichen, nicht nur gegen die aktuelle Online-Dokumentation. In der lokalen Testumgebung laufen **46 automatisierte Tests** erfolgreich:

- HTTP-Anmeldung, einmalige Neuanmeldung bei 401, Pagination und keine erneute Übermittlung bei Serverfehlern;
- Richtlinienanlage, Zuordnung, Verzögerung und Konfliktbehandlung;
- Schutz vor Sofortausführung, doppelten/parallelen Aufrufen, unsicheren Ergebnissen und veralteten Meldungen;
- Wiederherstellung der Auftragssperre und kontrollierte Freigabe nach einem sauberen Abschluss;
- tatsächliches Laden unter **homeassistant==2026.11.0**, Geräte/Entitäten, Aktionsaufrufe, Reload, Unload, neue/entfernte Hosts und Automatik-Opt-in.

Für die HA-Tests wird die PatchMon-Gegenseite simuliert; HTTP-Verhalten wird zusätzlich gegen einen lokalen aiohttp-Testserver geprüft. **Ein erfolgreicher Patchlauf wurde vom ersten Anwender in seiner Installation bestätigt. Die automatisierten Tests ersetzen dennoch keinen Funktionstest in der jeweiligen Zielumgebung.** Dafür zuerst einen einzelnen Testserver wie oben beschrieben verwenden. Es handelt sich um eine eigenständige Custom Integration, nicht um einen offiziell von PatchMon oder Home Assistant freigegebenen Bestandteil.

Tests reproduzieren (Python 3.14):

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

## API-Grundlage

- [PatchMon Quellcode v2.1.8](https://github.com/PatchMon/PatchMon/tree/v2.1.8)
- [Patching-Handler v2.1.8](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/handler/patching.go)
- [API-Router v2.1.8](https://github.com/PatchMon/PatchMon/blob/v2.1.8/server-source-code/internal/server/router.go)
- [PatchMon Planung und Richtlinien](https://patchmon.net/docs/patchmon-admin-guide/patch-policies-and-scheduling)
- [Home Assistant Config Flow](https://developers.home-assistant.io/docs/config_entries_config_flow_handler/)

Verwendete API-Pfade unter `/api/v1`: `auth/login`, `dashboard/hosts`, `patching/runs/active`, `patching/runs/{id}`, `patching/policies`, `patching/policies/{id}`, `patching/policies/{id}/assignments`, `patching/preview-run`, `patching/trigger`.
