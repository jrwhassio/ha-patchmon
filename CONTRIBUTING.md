# Entwicklung und Tests

Python 3.14 verwenden. Zum Reproduzieren der bisherigen Tests:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
```

Unter Windows die Befehle aus `.venv/Scripts` verwenden.

Änderungen an der Auftragserstellung müssen Fehlerfälle berücksichtigen: keine Sofortausführung ohne passende Zeitvorgabe, keine unkontrollierten Wiederholungen nach Timeout und kein Überschreiben fremder Richtlinien. Tests dürfen keine echten Server patchen.

Der Workflow unter `.github/workflows/tests.yaml` prüft dieselbe bekannte Home-Assistant-Version. Ein erfolgreicher Testlauf bestätigt nicht automatisch die Kompatibilität mit anderen PatchMon- oder Home-Assistant-Versionen.

## Vor der Erstveröffentlichung

Sobald der tatsächliche GitHub-Eigentümer und der betreuende Benutzer feststehen:

```bash
python scripts/configure_repository.py OWNER/REPOSITORY --maintainer GITHUB_BENUTZER
```

Dies trägt die tatsächlichen Dokumentations- und Issue-URLs sowie den Maintainer in das Manifest ein. Keine erfundenen Kontonamen oder fremden Organisationen eintragen. Anschließend Tests ausführen und Manifest, README und Bild prüfen. Die Entwicklung beginnt in einem privaten Repository. Der reguläre Marketplace-Weg kann erst nach einer ausdrücklich autorisierten öffentlichen Veröffentlichung verwendet werden. Als ersten Release-Tag `v0.1.0` verwenden; die Manifestversion bleibt `0.1.0`.

Vor einem neuen Release Quellcode und Release-Tag vergleichen, Versionsnummern konsistent halten und die Änderungen dokumentieren. Keine Zugangsdaten, echten Hostinventare oder produktiven Konfigurationen veröffentlichen.
