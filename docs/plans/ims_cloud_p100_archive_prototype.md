# Cloud-Prüfung P100: Paket und Ergebnisarchiv

Privater Prototyp auf AP8 (`d67249d723d98be0a0da59e7d9068d5b7991b802`).
Kein neues Release, keine neue Fachlogik und keine Erweiterung des Horizonts.
Die Ablage ist nur bei gesetztem `IMS_MARKET_RESULT_DB` sowie ausdrücklicher
Speicheranforderung aktiv. Die Oberfläche bleibt unverändert.

## Installierter Teststart (Linux)

1. Das installierbare Python-Paket aus `python_port[web]` bauen, dann in eine
   frische virtuelle Umgebung außerhalb des Checkouts installieren.
2. Die Oberfläche mit `npm ci --prefix frontend` und
   `npm run build --prefix frontend` erstellen. Die bereitgestellte
   Ressourcenstruktur mit `frontend/dist`, `seminar_cases` und
   `docs/handbook` separat zum Python-Paket ablegen.
3. Das Zielverzeichnis als `IMS_RESOURCE_ROOT` setzen, optional ein separates
   lokales Verzeichnis für `IMS_MARKET_RESULT_DB` wählen. Vom Verzeichnis
   außerhalb des Checkouts die installierte API ausschließlich auf Loopback
   starten: `python -I -m uvicorn ims.api.app:app --host 127.0.0.1 --port 8241`.
   Keine alte Metadatenbank anbinden.

## Rechnerischer Referenzfall

`POST /api/market/shock-case` mit `{"case_id":"life_demand_shock","period_count":100}`.
Das vollständige `shock_bundle` unverändert mit `POST /api/market/explore`
rechnen. Erwartete Modell- und Ansichtsprüfsummen stehen im
[AP8-Prüfbericht](../reports/ims_ap8_modelworld_verification.json).
Die Ansicht und das Modell haben bewusst getrennte Prüfsummen.

## Ergebnis ablegen und wieder öffnen

- Dasselbe Bündel per `POST /api/market/calculate` mit
  `X-IMS-Save-Result: 1` berechnen und speichern. Die Antwort enthält
  `X-IMS-Saved-Result`. Die Transaktion schreibt nur fertig gerechnete Ergebnisse.
- `GET /api/market/results/{id}` liest die vollständige Modellantwort mit
  Baseline und Variante; `GET /api/market/results/{id}/source.json`
  liest die tatsächlich verwendete Eingabe inklusive Seed, Fall und Vertragsversion.
  Die Archivkennung bindet Modell-/Eingabeschema, Anwendungsversion und beide
  Byte-Prüfsummen; die Modellprüfsumme bleibt davon getrennt.
- Bei Neustart muss das Öffnen mit absichtlich gesperrtem Rechenkern funktionieren.
  Fehlgeschlagene Läufe/Schreibvorgänge erzeugen keinen fertigen Datensatz.
  Ein beschädigter Datensatz wird abgewiesen, nicht still neu gerechnet.
- Noch kein Ergebnisbrowser, kein öffentlicher Server, keine Retention-Automatik.
  Zugriffe sind für die private Loopback-Workbench vorgesehen.
