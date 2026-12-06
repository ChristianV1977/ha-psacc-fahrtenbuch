# PSA Car Controller Fahrtenbuch

Home-Assistant-Custom-Integration für Fahrzeuge (Opel/Peugeot/Citroën/DS/Vauxhall), die über das Add-on **PSA Car Controller** (psacc) angebunden sind. Sie ersetzt YAML-REST-Sensoren, REST-Commands, Shell-Commands und Helper durch **eine** Integration und führt ein **Fahrtenbuch** (SQLite) mit Monats-/Gesamtauswertung. Alle Daten bleiben lokal, es gibt keine Cloud außer der des Add-ons und optional Nominatim für Ortsnamen.

*English: HA custom integration on top of the PSA Car Controller add-on: vehicle sensors, remote buttons, charge limit, hourly wakeup and a local SQLite trip logbook (ignition-based trip detection, consumption from SoC difference, monthly/overall statistics, notes per trip). No shell commands needed.*

## Installation

**HACS:** Custom repository `https://github.com/ChristianV1977/ha-psacc-fahrtenbuch`, Kategorie "Integration", installieren, HA neu starten.
**Manuell:** `custom_components/psacc_fahrtenbuch` nach `<config>/custom_components/` kopieren.
Danach: Einstellungen > Geräte & Dienste > Integration hinzufügen > "PSA Car Controller Fahrtenbuch". Der Dialog fragt die psacc-URL (Standard `http://b9f12d83-psacc:5000`), das Fahrzeug (aus `/get_vehicles`), den Namen (Präfix der Entity-IDs) und die angenommene Akkukapazität. Es ist ein Eintrag möglich (ein Fahrzeug).

## Funktionen

- **Sensoren** (Abfrage per Koordinator, Standard 20 s; SOH stündlich, Ladesteuerung alle 15 min, nicht während des Ladens; nur Cache-Lesezugriffe, `charge_control` ohne `always_check`): Batterie-SOC, Reichweite, Kilometerstand, Spannung, SOH, Außentemperatur, Umgebungslicht, Zündung, Geschwindigkeit, Türen, Lademodus, -rate, -status, verbleibende Ladezeit, Vorklimatisierung (Status/Fehler sowie abgeleitet Zustand `aus/angefordert/laeuft/beendet/nicht_gestartet/fehlgeschlagen`, Restlaufzeit in Minuten und die letzten Antworten aus dem Add-on-Log als Diagnose-Sensor, siehe unten), letztes Cloud-Update (Zeitstempel), nächste Stoppzeit. Dazu Binärsensoren (angesteckt, in Bewegung, Cloud-Daten aktuell, Fahrt aktiv) und ein `device_tracker` (Standort).
- **Steuerung:** Button Wakeup, Schalter Vorklimatisierung, `number` Ladelimit, `time` Ladezeit. Hupe, Lichter, Türen ver-/entriegeln sind als Buttons vorhanden, aber standardmäßig **deaktiviert** (reale Fahrzeugaktion). Laden starten/stoppen ist bewusst nicht enthalten.
- **Laderate:** Liefert die Cloud beim AC-Laden keine `charging_rate` (Ladestatus `in_progress`), wird sie aus dem SoC-Anstieg berechnet: (ΔSoC / Δt) × Reichweite pro % (Mittel Reichweite/SoC), Basis mindestens 30 min (Fenster 3 h), ohne SoC-Anstieg bleibt der letzte Wert. Attribute `quelle` = `cloud` oder `berechnet`, `methode` = `soc`, `basis_minuten` = Basis der Berechnung. Nach einem HA-Neustart fehlt der erste berechnete Wert.
- **12-V-Batterie:** Sensor `sensor.mokka_12v_batterie` zeigt `battery.voltage` der psacc-Antwort unverändert als Prozent (Ladezustand der 12-V-Bordbatterie; Quelle: psacc Issue #765, openHAB-Binding). Der ältere Sensor `sensor.mokka_batteriespannung` (Wert ×4, aus einem früheren HA-Template übernommen) ist **veraltet**: Altwert ×4, nicht die Packspannung. Er bleibt vorerst unverändert für die Historie und wird nach der Statistik-Migration in einem Folge-Release entfernt.
- **Wakeup:** per Button/Service `wakeup` (Fehler, auch psacc-Rate-Limit-Antwort, werden als Fehlermeldung angezeigt) und automatisch (Option „Automatisch wecken“, Standard an): Alle 5 Minuten wird geprüft, und geweckt wird nur, wenn das Fahrzeug nicht lädt (psacc weckt dabei selbst) und die Cloud-Daten älter als die Schwelle sind (Option „wakeup_schwelle_min“, 15 bis 60 Minuten, Standard 30). Nach einem Weckversuch (auch einem fehlgeschlagenen, z. B. Rate-Limit-Antwort `{"error"}`) wird frühestens nach Ablauf der Schwelle erneut geweckt (schont das psacc-Rate-Limit). Liegt die 12-V-Batterie unter `wakeup_12v_min` (Standard 50 %), gilt statt dessen die längere Schwelle `wakeup_schwelle_12v_min` (Standard 90 min, 30 bis 240; mindestens `wakeup_schwelle_min`). Diagnose-Attribute am Sensor „Cloud-Daten aktuell“: `auto_wake_modus` (normal/sparsam), `auto_wake_schwelle_min`, `auto_wake_anzahl`, `auto_wake_letzter`. Manueller Button/Service ist nie begrenzt. Kein Wecken bei Ladeende. Periodische Lesezugriffe nutzen nur den psacc-Cache (`get_vehicleinfo?from_cache=1`).
- **Fahrtenbuch:** Fahrtbeginn bei Zündung `StartUp`, Ende bei `Stop`. Erfasst Zeiten (PSA-Zeitstempel, lokal), Orte, Distanz, Dauer, Ø-Geschwindigkeit, Verbrauch = (SoC-Start − SoC-Ende)/100 × Akkukapazität (nur bei SoC-Abfall, sonst 0 und Markierung "SoC Anstieg"), Hinweis "Cloud-Daten evtl. veraltet" (Daten > 30 min) und "Kilometerstand-Anomalie ignoriert". 90 s nach Fahrtbeginn wird der SoC-Startwert korrigiert, falls die Cloud inzwischen frischer ist. Orte: Zone (z. B. "Zuhause") hat Vorrang, sonst Nominatim (max. 1 Anfrage/s, eigener User-Agent, abschaltbar). Die laufende Fahrt überlebt einen HA-Neustart.
- **Auswertung:** Sensoren für Monat (gewählt) und Gesamt (Fahrten, km, kWh, kWh/100 km, kWh/Fahrt); Auswahl über `select` Monat, `number` Jahr, Button "aktueller Monat". Fahrtenliste als Attribut `trips` am Sensor `…_fahrtenbuch_monat_fahrten`. Monats-Cache nur für abgeschlossene Monate, wird bei Nachträgen verworfen.
- **Hinweis je Fahrt:** `number` Bearbeiten-ID wählt die Fahrt und füllt `text` Hinweis vor; Button "Hinweis speichern" schreibt.
- **Services:** `hinweis_setzen`, `soc_anstieg_setzen`, `fahrten_abfragen` (Antwortdaten, Monat oder gesamt), `fahrt_hinzufuegen`, `auswahl_setzen`, `wakeup`. Event `psacc_fahrtenbuch_fahrt_erfasst` (ID, km, kWh).

## Daten und Migration

Die Fahrten liegen in `<config>/psacc_fahrtenbuch/fahrten.db`. Existiert dort bereits eine Datenbank im Schema des früheren Skript-Fahrtenbuchs (`fahrten`, `monatswerte`), wird sie unverändert weiterverwendet (IDs bleiben erhalten); es genügt, die Datei vor dem ersten Start dorthin zu kopieren. Beim Entfernen der Integration bleibt die Datei bewusst erhalten.

## Dashboard

[`examples/dashboard-fahrtenbuch.yaml`](examples/dashboard-fahrtenbuch.yaml) (Raw-Konfigurationseditor, unter `views:`). Für ein anderes Präfix: `python3 tools/gen_dashboard.py PRAEFIX`.

## Lovelace-Karte `custom:psacc-fahrzeug-card`

Die Integration liefert die Karte mit und lädt sie selbst (kein Lovelace-Resource-Eintrag nötig; nach dem ersten Start einmal den Browser-Cache leeren). Die Karte erscheint im Karten-Dialog als "PSA Fahrzeug". Sie zeigt Stand der Cloud-Daten, Ladeinfo, Klima (Tippen = umschalten, lange drücken = Details; nach dem Tippen pulsiert das Symbol, bis das Fahrzeug den neuen Zustand meldet, weitere Taps sind solange gesperrt, nach `climate_timeout` erscheint "Befehl nicht bestätigt"), Stecker (grün lädt, orange angesteckt ohne Laden, grau = PSA meldet nicht angesteckt / nicht bestätigt, rot nur bei Ladefehler), Reichweite, Ladestand, Fahrleistung und das Ladelimit (− / +, wird nach `limit_delay` gesammelt gesetzt). Nicht verfügbare Werte erscheinen als "–"; fehlen Ladestand und Update, steht "Keine Fahrzeugdaten" in der Karte.

```yaml
type: custom:psacc-fahrzeug-card
config_entry_id: <ID des Eintrags>   # oder device_id; im Editor per Dropdown
# image: /local/mein-auto.jpg        # optional, Standard: neutrale mitgelieferte Silhouette
# show_climate / show_plug / show_range / show_soc / show_odometer / show_charge_info / show_updated / show_limit: true
# limit_step: 5      # 1..20
# limit_delay: 3000  # ms
# climate_timeout: 240000  # ms, Sperre/Frist fuer die Klima-Bestaetigung (min. 5000)
# entities:          # optionaler Override je Element
#   soc: sensor.mokka_batterie_soc
#   range, odometer, charge_status, charge_time, charge_rate, updated, plug, limit, climate
#   charging: binary_sensor.wallbox_laedt   # optional, externe Quelle fuer "laedt" (z. B. Wallbox); gilt bei "on"
# charging_state: on   # optional, Vergleichswert fuer charging (z. B. in_progress bei einem Sensor)
```

**Eigenes Foto:** Bild unter `<config>/www/` ablegen (z. B. `www/mokka.jpg`) und `image: /local/mokka.jpg` setzen (Format 4:3 empfohlen).

Beispiel für eine komplette Ansicht (Gauges und Verlauf bleiben Standardkarten):

```yaml
type: sections
sections:
  - type: grid
    cards:
      - type: custom:psacc-fahrzeug-card
        device_id: <Geräte-ID>
      - type: gauge
        name: Ladung
        entity: sensor.mokka_batterie_soc
        min: 0
        max: 100
        segments:
          - {from: 0, color: "#db4437"}
          - {from: 20, color: "#ffa600"}
          - {from: 40, color: "#43a047"}
      - type: gauge
        name: Spannung
        entity: sensor.mokka_batteriespannung
        min: 200
        max: 300
        segments:
          - {from: 200, color: "#db4437"}
          - {from: 220, color: "#ffa600"}
          - {from: 235, color: "#43a047"}
      - type: history-graph
        title: Laderate
        hours_to_show: 24
        entities:
          - sensor.mokka_laderate
```

## Screenshots

Das Bild zeigt Demo-Werte; Orte, Zeiten und Hinweise der Fahrtenliste sind frei erfunden.

**Fahrtenbuch-Dashboard** ([`examples/dashboard-fahrtenbuch.yaml`](examples/dashboard-fahrtenbuch.yaml)): Gesamt- und Monatsauswertung, Hinweis je Fahrt bearbeiten und die Fahrtenliste.

![Fahrtenbuch-Dashboard](docs/screenshots/fahrtenbuch.png)

**Fahrzeugkarte** (`custom_components/psacc_fahrtenbuch/frontend/psacc-fahrzeug-card.js`, hier mit neutraler Silhouette statt Fahrzeugfoto):

| A/C läuft, Laden aktiv | A/C schaltet… | A/C aus, angesteckt |
| --- | --- | --- |
| ![A/C läuft](docs/screenshots/fahrzeugkarte-laeuft.png) | ![A/C schaltet](docs/screenshots/fahrzeugkarte-schaltet.png) | ![A/C aus](docs/screenshots/fahrzeugkarte-aus.png) |

## Datenschutz

Fahrten enthalten Orte und frei wählbare Hinweise (oft Personen). Die Fahrtenliste (`trips`) ist per `_unrecorded_attributes` vom Recorder ausgenommen, Diagnosedaten schwärzen VIN, URL, Koordinaten und Fahrten. **Empfohlen:** `text.*_fahrtenbuch_hinweis` und `device_tracker.*` aus Recorder, Logbuch und InfluxDB ausschließen. Nominatim erhält nur Koordinaten außerhalb von Zonen. Das Repo enthält keine echten Daten (Tests nutzen fiktive Werte und anonymisierte Antworten).

## Entwicklung

`python3 -m venv .venv && .venv/bin/pip install -r requirements_test.txt && .venv/bin/python -m pytest tests` (HA-Tests gegen echtes Home Assistant, Python 3.13). Karten-Logik: `node --test tests/js/*.test.mjs` (nur Entwicklung). Selbsttest gegen eine Kopie einer echten Datenbank: `python3 tools/selftest_real_db.py <kopie.db>`. Übersetzungen werden mit `tools/gen_translations.py` erzeugt. Lizenz: MIT.

## Hinweis zu HACS und GitLab

HACS unterstützt nur öffentliche GitHub-Repositories. Die Entwicklung läuft auf einer privaten GitLab-Instanz; das GitHub-Repo ist ein Spiegel. Nicht affiliiert mit Stellantis oder dem psacc-Projekt.

## Änderungen

- **1.0.6** Karte: Stecker-Farben (Variante B: rot nur bei Ladefehler, grau + Tooltip "Stecker: nicht bestätigt" wenn nicht angesteckt); A/C zeigt "schaltet…" (Puls, bei reduzierter Bewegung Farbe), sperrt Klicks bis zur Bestätigung oder `climate_timeout`, schaltet mit explizitem turn_on/turn_off statt toggle.
- **1.0.7** Karte: A/C-Tippen schaltet zuverlässig (natives Klick-Ereignis statt Pointer-Heuristik); More-Info nur per Gedrückthalten (700 ms, bei Bewegung abgebrochen) und nicht während "schaltet…"; Tippen während Pending zeigt "schaltet…" statt Dialog.
- **1.0.8** Karte: Hinweise zum A/C ("schaltet…", "Befehl nicht bestätigt", "Befehl fehlgeschlagen") stehen linksbündig direkt unter dem A/C-Symbol statt mittig, kleinere Schrift mit Textschatten, Umbruch auf schmalen Karten.
- **1.0.9** Karte: laufendes A/C deutlich sichtbar (Lüfter dreht sich, Verlauf Blau→Rot mit Glow; bei reduzierter Bewegung ohne Drehung). Zustände: aus weiß, schaltet orange pulsierend, läuft Blau/Rot drehend, unbekannt grau.
- **1.0.10** Karte: beim laufenden A/C dreht sich jetzt nur der Lüfter (eigenes Lüfter-Symbol, `inline-block` mit Drehpunkt Mitte; vorher drehte der Inline-Host nicht), der Schriftzug "A/C" steht statisch darunter. Bei reduzierter Bewegung (Systemeinstellung des Geräts) bleibt die Drehung aus.
- **1.0.11** Vorklimatisierung: Sensoren Zustand, Restlaufzeit, Fehlergrund, Antwort aus dem Add-on-Log.
- **1.0.12** Karte: unter dem A/C-Symbol eine Zeile mit dem Status (angefordert, nicht gestartet, fehlgeschlagen, beendet; bei aus leer), solange der Lauf nicht läuft, danach nur die Restlaufzeit in Minuten. Log-Auswertung: Befehlszeilen mit Präfix "Preconditioning:" und Python-Dict-Payload werden erkannt, Zeitstempel als UTC.

## Vorklimatisierung: Zustand, Restlaufzeit, Antworten

- `Vorklimatisierung Zustand`: wird aus dem rohen Status und dem Zeitpunkt des Schalter-Befehls abgeleitet. `angefordert` bis 2 Minuten nach dem Einschalten, danach `nicht_gestartet` (bis 30 Minuten), wenn das Fahrzeug nicht auf `Enabled` wechselt. `laeuft` bei `Enabled`, `beendet` bei `Finished`, `fehlgeschlagen` bei gemeldeter Fehlerursache.
- `Vorklimatisierung Restlaufzeit`: Schaetzung 20 Minuten minus Laufzeit, nur waehrend `laeuft`.
- `Vorklimatisierung Antwort` (Diagnose): letzte `ThermalPrecond`-Meldungen des Add-ons (Befehl, Prozessschritte, `return_code`) ohne VIN und Konto-ID, Verlauf als Attribut `verlauf` (30 Eintraege, bleibt ueber Neustarts). Die Zeilen werden nach dem Einschalten (nach 2,5 und 5,5 Minuten) und beim Start per Supervisor aus dem Add-on-Log gelesen; ohne Supervisor bleibt der Sensor leer.
