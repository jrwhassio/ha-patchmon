# PatchMon Community für Home Assistant

![Neutrales Server-Schild-Symbol](custom_components/patchmon/brand/icon.png)

**Inoffizielle Community-Integration zur Überwachung von PatchMon und zum Erstellen zeitgesteuerter Patchaufträge aus Home Assistant.**

Dieses eigenständige Projekt steht in keiner offiziellen Verbindung zu PatchMon oder der Open Home Foundation und wird von diesen nicht unterstützt oder zertifiziert. Die Namen werden zur Beschreibung der Kompatibilität verwendet. Das Symbol ist ein eigenes Server-Schild-Motiv ohne fremden Schriftzug oder offizielles Herstellerlogo.

## Version und Kompatibilität

| Bestandteil | Stand |
|---|---|
| Integration | 0.2.0-beta.2 (Testversion) |
| Home Assistant | Automatisiert getestet mit 2026.11.0 und 2026.12.0 |
| PatchMon | Implementiert anhand der API und des Quellcodes von 2.1.8 |
| Praxistest | V0.1.1: Patchlauf vom Anwender bestätigt; V0.2.0-beta.2: echter Agentlauf noch offen |
| Andere Versionen | Noch nicht als kompatibel bestätigt |

## Funktionen

Die V0.2-Testversion ergänzt einen Wochenplan und selektive Sicherheitsupdates. Ab beta.2 stehen sämtliche Planungsparameter direkt in der Geräteoberfläche zur Verfügung. [Bedienung der Geräteoberfläche](docs/V02_BEDIENUNG.md) · [Testanleitung und Grenzen](docs/V02_TESTVERSION.md). Die bestehende Planung bleibt beim Upgrade unverändert, bis ausdrücklich ein neuer Plan übernommen wird.

- Automatische Erkennung der in PatchMon sichtbaren Server, Abruf alle fünf Minuten.
- Sensoren für Updatezahlen, Sicherheitsupdates, letzte Meldung und Neustartbedarf.
- Patchzeit pro Server oder Verzögerung über eine Home-Assistant-Aktion.
- Manuelle oder ausdrücklich pro Server aktivierte automatische Auftragserstellung.
- Prüfung aktiver Aufträge und dauerhafte Auftragssperre gegen wiederholte Übermittlung.
- Anzeige aktiver Patchaufträge und des letzten von dieser Integration verfolgten Auftrags.

Die Automatik ist für neue Server ausgeschaltet. PatchMon und seine Agenten führen die Updates aus. Diese Integration verändert keine PatchMon-Module oder Lizenzprüfungen.

## Installation über den Marketplace

Das Repository ist öffentlich zugänglich. Es ist nicht im allgemeinen Marketplace-Katalog gelistet und kann über seinen GitHub-Link hinzugefügt werden.

1. In Home Assistant **Einstellungen → Marketplace → Über Link hinzufügen** öffnen.
2. `https://github.com/jrwhassio/ha-patchmon` eingeben. Für benutzerdefinierte Repositorys ist eine GitHub-Verbindung erforderlich.
3. Als Integration installieren und Home Assistant bei entsprechender Aufforderung neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → PatchMon Community** öffnen.
5. PatchMon-Adresse mit `http://` oder `https://`, lokalen Benutzernamen und Passwort eintragen.

Der Marketplace verwendet weiterhin die Datei `hacs.json`. Ein öffentliches Repository wird nicht automatisch in den allgemeinen Katalog aufgenommen; es kann zunächst über seinen Link hinzugefügt werden.

### Vorhandene manuelle Installation

Vor der Übernahme in die Marketplace-Verwaltung ein vollständiges Backup erstellen. Die bestehende Integration nicht löschen: Die Domain bleibt `patchmon`, damit Konfiguration und Gerätezuordnung erhalten bleiben können. Den Marketplace dasselbe Repository installieren lassen und anschließend die bestehende Verbindung und ihre Einstellungen prüfen. Eine solche Übernahme wurde noch nicht praktisch getestet.

### Manuelle Installation

Den Ordner `custom_components/patchmon` einschließlich `brand` nach `/config/custom_components/patchmon` kopieren und Home Assistant vollständig neu starten. Danach die Integration über Geräte & Dienste hinzufügen. Manuell installierte Dateien werden ohne Übernahme in den Marketplace nicht automatisch aktualisiert.

## Voraussetzungen

- PatchMon mit verfügbaren Modulen `patching` und `patching_policies`.
- Lokaler Benutzer mit `can_view_hosts` und für Schreibaktionen `can_manage_patching`.
- Verbindung von Home Assistant zu PatchMon.
- Interaktive Zwei-Faktor-Anmeldung und SSO werden in 0.1.0 nicht unterstützt. Scoped Integration-API-Schlüssel reichen für die verwendeten Schreibaktionen nicht aus.

## Zeitplanung und Grenzen

Die erste Version unterstützt einen täglichen nächsten Startzeitpunkt oder eine Verzögerung. Die V0.2-Testversion bietet zusätzlich einen Wochenplan. In beta.2: **Einstellungen → Geräte & Dienste → PatchMon Community → Geräte → Server → Konfiguration**. Alternativ bleibt die Aktion `patchmon.configure_weekly` verfügbar. Ein einmaliges Datum und ein verbindliches Fensterende fehlen weiterhin. Die feste Uhrzeit wird von PatchMon interpretiert; die tatsächlich wirksame Zeitzone vor dem ersten Auftrag prüfen. Beim ersten Praxistest wurde die eingegebene Zeit in UTC geplant.

Unterstützt werden Patchaufträge für Debian, Ubuntu, Raspbian beziehungsweise Raspberry Pi OS und FreeBSD. Ein Auftrag betrifft alle Paketupdates des Servers. Keine Auswahl einzelner Pakete, selektive Sicherheitsupdates nur im ausdrücklich aktivierten V0.2-Sofortmodus auf APT-Hosts, keine Docker-Image-Updates und keine eigenen Neustartbefehle.

Das Ausschalten der Automatik oder Entfernen der Integration storniert keine bereits in PatchMon geplanten Aufträge. Zeitänderungen verschieben bereits angelegte Aufträge nicht.

## Bekannte Einschränkungen

- Wird ein gespeicherter Patchauftrag nicht gefunden (HTTP 404), läuft die Überwachung weiter. Die Auftragssperre bleibt erhalten; vor einem manuellen Zurücksetzen den Auftrag in PatchMon prüfen.
- Eine alte Fehlermeldung kann nach erfolgreicher Zeitkonfiguration noch im Patchstatus stehen. Nach erfolgreicher Auftragserstellung wird sie entfernt.
- Eine fremde direkte Richtlinienzuordnung wird nicht übernommen oder überschrieben.
- Nach einem erfolgreichen Lauf bleibt die Auftragssperre bestehen, bis eine neue Meldung mit null Updates vorliegt. Bei verbleibenden Paketen oder Fehlern muss ein neuer Versuch nach Prüfung bewusst freigegeben werden.
- Die V0.2-Testversion enthält Beispielkarten und ein optionales Alarm-Blueprint. Die native Geräteoberfläche benötigt keine zusätzlichen Frontend-Komponenten. Ein echtes PatchMon-/Agent-Labor und die visuelle Browserabnahme bleiben gesonderte Nachweise.

## Anleitung und Pflege

- [Deutsche Bedienungsanleitung](docs/ANLEITUNG.md)
- [Versionshinweise](CHANGELOG.md)
- [Hinweise zu Marke und Bild](NOTICE.md)
- [Beiträge und Tests](CONTRIBUTING.md)
- [Hinweise zu Zugangsdaten](SECURITY.md)

Bei einer neuen Home-Assistant- oder PatchMon-Version muss die Kompatibilität geprüft werden. Der Marketplace verteilt von diesem Projekt veröffentlichte Updates; er prüft keine PatchMon-API-Kompatibilität. Der mitgelieferte Testworkflow prüft die Stände 2026.11.0 und 2026.12.0 bei Änderungen, keine laufende automatische Prüfung neuer Hersteller-Releases.

## Lizenz

Der eigene Projektcode steht unter der [MIT-Lizenz](LICENSE). Fremde Produktnamen und Marken sind davon nicht erfasst. Es werden weder PatchMon-Servercode noch offizielle Herstellerlogos mitgeliefert.
