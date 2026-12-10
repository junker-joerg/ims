# IMS 2.0 beta.1: Vorstandssaal und CSO-Pilot auf F1-Ebene

Pilotauftrag vom 10.12.2026: Die in der privaten Klickprobe erprobte
Spieloberfläche ins IMS-Repository übernehmen, zunächst einen ressortbezogenen
Weg auf die erste Führungsebene mit anschließender Vorstandsentscheidung bauen.

- Einstieg über die Workbench. Vorstandssaal, CSO-Büro (Kfz-Produkt und
  Vertrieb), Empfehlung mit Begründung nach oben, separater Beschluss,
  fünf Ergebnisansichten in der Reihenfolge CEO/CFO/CIO/COO/CSO.
- Das Büro kennt im Januar nur den letzten abgeschlossenen Modellstand
  (P15), Fallparameter und die im Planspiel angekündigte Konkurrenz.
  Keine Ergebnisse, Sieger oder Kenntnis einer Rivalenstrategie vor dem Beschluss.
- Die Ergebnisansicht verwendet vier vorberechnete P25-Kombinationen des
  vorhandenen Kfz-Schocks. Kern und Schockmechanik bleiben unverändert.
  Die vollständigen Zwei-Seiten-Läufe können in einem lokalen SQLite-Archiv
  reproduziert und ohne erneutes Rechnen geöffnet werden. Keine automatische
  Rechnung, keine persönlichen Informationen und keine Internetanfrage im Pilot.
- Öffentlicher Code verwendet fiktive Rollen ohne Personennamen. Keine
  Erweiterung der Freigabe der privaten Klickprobe. Keine Veröffentlichung als
  GitHub Release und kein Merge im Rahmen dieses Entwurfs.
- AP9-Seminarabnahme und separate Entscheidungstore bleiben offen.
  Danach: weitere Ressorts nach Nutzen; externe Teams-Termine nur als echter,
  separat autorisierter Workflow; KI-Callcenter und unternehmensspezifische
  Wirkungsmatrizen als Modellmodule mit getrennten Vertrags-/Kalibrierungstoren.
  Keine echte Teams-Verbindung, keine Callcenter-Wirkungsdaten in beta.1.

## Start und Reproduktion

Nach dem normalen Workbench-Start im Browser **Vorstandssaal öffnen** wählen.
Für den Pilot ist kein Netzwerkdienst, API-Schlüssel oder vorbereiteter
lokaler Datenbestand nötig. MW = Modellwährung. Januar bis Oktober sind ein
fiktiver Kalender, keine empirische Datierung der Rechnungen.

Für die Fachprüfung (im Repo-Stamm, mit installiertem `python_port[web]`):

```text
python scripts/boardroom/pilot.py calculate --archive pilot.sqlite3 --ids pilot-ids.json --out pilot-runs.js
python scripts/boardroom/pilot.py reopen --archive pilot.sqlite3 --ids pilot-ids.json --out pilot-reopened.js
```

Die beiden JS-Dateien müssen bytegleich zum eingebauten Referenzdatensatz
`frontend/public/boardroom/runs.js` sein. Archiv und IDs nicht einchecken.
Der Generator vergleicht dieselben beiden Modellversicherer und Angebotswerte
unter identischem Schock; allein die Preisreaktion je Haus wird variiert.
Nur der Verfahrensstand vor dem Beschluss (P15) ist im Büro sichtbar. P20
beschreibt in der rückblickenden Auswertung nur den Stand vor Markteintritt,
nicht das Wissen im Januar. Das Archiv enthält jeweils beide Modellseiten und
die exakten Eingaben. Ein fehlender oder fehlerhafter Lauf erzeugt keinen neuen
vollständigen Satz von exportierten Daten. Kein geänderter IMS-Rechenkern.

Produktbuild: 2.0.0-beta.1, Windows-Dateiversion 2.0.0.32769; die bestehende
Alpha-Nummerierung bleibt in der unteren Hälfte, der stabile Release-Endpunkt
bleibt 65535. Historische AP8/9-Abnahmen werden dadurch nicht ersetzt.
