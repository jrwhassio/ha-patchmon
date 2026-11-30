# PatchMon Community für Home Assistant

![Neutrales Server-Schild-Symbol](custom_components/patchmon/brand/icon.png)

**Inoffizielle Community-Integration zur Überwachung von PatchMon und zum Erstellen zeitgesteuerter Patchaufträge aus Home Assistant.**

Dieses eigenständige Projekt steht in keiner offiziellen Verbindung zu PatchMon oder der Open Home Foundation und wird von diesen nicht unterstützt oder zertifiziert. Die Namen werden zur Beschreibung der Kompatibilität verwendet. Das Symbol ist ein eigenes Server-Schild-Motiv ohne fremden Schriftzug oder offizielles Herstellerlogo.

## Version und Kompatibilität

| Bestandteil | Stand |
|---|---|
| Integration | 0.1.0, erste Version |
| Home Assistant | Automatisiert getestet mit 2026.11.0 |
| PatchMon | Implementiert anhand der API und des Quellcodes von 2.1.8 |
| Praxistest | Erfolgreicher Patchlauf von einem Anwender bestätigt |
| Andere Versionen | Noch nicht als kompatibel bestätigt |

## Funktionen

- Automatische Erkennung der in PatchMon sichtbaren Server, Abruf alle fünf Minuten.
- Sensoren für Updatezahlen, Sicherheitsupdates, letzte Meldung und Neustartbedarf.
- Patchzeit pro Server oder Verzögerung über eine Home-Assistant-Aktion.
- Manuelle oder ausdrücklich pro Server aktivierte automatische Auftragserstellung.
- Prüfung aktiver Aufträge und dauerhafte Auftragssperre gegen wiederholte Übermittlung.
- Anzeige aktiver Patchaufträge und des letzten von dieser Integration verfolgten Auftrags.

Die Automatik ist für neue Server ausgeschaltet. PatchMon und seine Agenten führen die Updates aus. Diese Integration verändert keine PatchMon-Module oder Lizenzprüfungen.

## Private Entwicklungsphase

Das Repository wird zunächst privat im Konto `jrwhassio` geführt. Es ist nicht im allgemeinen Marketplace-Katalog veröffentlicht. Der reguläre Marketplace-Installations- und Updateweg setzt ein öffentliches Repository voraus und ist während dieser privaten Phase nicht verfügbar. Die bisherige manuelle Installation bleibt der vorgesehene Weg.

Entwicklungsstand und Quellcode werden über dieses private Repository verwaltet. Es werden keine produktiven Zugangsdaten oder Serverinventare mitgeliefert. Eine spätere Veröffentlichung erfolgt nur nach bewusster Entscheidung des Eigentümers.

## Spätere Installation über den Marketplace

Falls der Eigentümer das Repository später öffentlich zugänglich macht und eine Release-Version bereitstellt:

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

Die erste Version unterstützt einen täglichen nächsten Startzeitpunkt oder eine Verzögerung. Es gibt keine Wochentagsauswahl, kein einmaliges Datum und kein verbindliches Fensterende. Die feste Uhrzeit wird von PatchMon interpretiert; die tatsächlich wirksame Zeitzone vor dem ersten Auftrag prüfen. Beim ersten Praxistest wurde die eingegebene Zeit in UTC geplant.

Unterstützt werden Patchaufträge für Debian, Ubuntu, Raspbian beziehungsweise Raspberry Pi OS und FreeBSD. Ein Auftrag betrifft alle Paketupdates des Servers. Keine Auswahl einzelner Pakete, keine ausschließliche Auswahl von Sicherheitsupdates, keine Docker-Image-Updates und keine eigenen Neustartbefehle.

Das Ausschalten der Automatik oder Entfernen der Integration storniert keine bereits in PatchMon geplanten Aufträge. Zeitänderungen verschieben bereits angelegte Aufträge nicht.

## Bekannte Einschränkungen von 0.1.0

- Eine alte Fehlermeldung kann nach erfolgreicher Zeitkonfiguration noch im Patchstatus stehen. Nach erfolgreicher Auftragserstellung wird sie entfernt.
- Eine fremde direkte Richtlinienzuordnung wird nicht übernommen oder überschrieben.
- Nach einem erfolgreichen Lauf bleibt die Auftragssperre bestehen, bis eine neue Meldung mit null Updates vorliegt. Bei verbleibenden Paketen oder Fehlern muss ein neuer Versuch nach Prüfung bewusst freigegeben werden.
- Alarme, Alarm-Blueprints, eigenes Dashboard und Wochentagsplanung sind nicht Bestandteil dieser Version.

## Anleitung und Pflege

- [Deutsche Bedienungsanleitung](docs/ANLEITUNG.md)
- [Versionshinweise](CHANGELOG.md)
- [Hinweise zu Marke und Bild](NOTICE.md)
- [Beiträge und Tests](CONTRIBUTING.md)
- [Hinweise zu Zugangsdaten](SECURITY.md)

Bei einer neuen Home-Assistant- oder PatchMon-Version muss die Kompatibilität geprüft werden. Der Marketplace verteilt von diesem Projekt veröffentlichte Updates; er prüft keine PatchMon-API-Kompatibilität. Der mitgelieferte Testworkflow prüft den bekannten Stand 2026.11.0 bei Änderungen, keine laufende automatische Prüfung neuer Hersteller-Releases.

## Lizenz

Der eigene Projektcode steht unter der [MIT-Lizenz](LICENSE). Fremde Produktnamen und Marken sind davon nicht erfasst. Es werden weder PatchMon-Servercode noch offizielle Herstellerlogos mitgeliefert.
