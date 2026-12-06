# Changelog

## 1.0.18
- Karte: Neue optionale Einstellung `entities.charging` (externe Entity fuer "laedt", z. B. Wallbox) mit optionalem Vergleichswert `charging_state` (Standard `on`). ODER-Verknuepfung mit dem psacc-Ladestatus: meldet die externe Quelle "laedt", werden Stecker-Symbol, Ladeinfo und Batterie-Symbol wie bei `in_progress` dargestellt (Stecker gilt dann als angesteckt, psacc `failure` bleibt rot); Restzeit und Rate nur, wenn psacc sie liefert. Ohne die Option unveraendert.

## 1.0.17
- 12-V-Schutz: Liegt die 12-V-Batterie unter `wakeup_12v_min` (Standard 50 %), gilt fuer das automatische Wecken die laengere Schwelle `wakeup_schwelle_12v_min` (Standard 90 min, 30-240; mindestens `wakeup_schwelle_min`). Attribute am Sensor "Cloud-Daten aktuell": `auto_wake_modus` (normal/sparsam), `auto_wake_schwelle_min`.
- Laderate-Fallback rechnet aus dem SoC-Anstieg: (dSoC / dt) x Reichweite pro %, Basis mindestens 30 min, sonst letzten Wert halten. Attribut `methode` = `soc`.
- Auto-Wake: erfolgreiche Weckversuche im Debug-Log, Attribute `auto_wake_anzahl` und `auto_wake_letzter`.

## 1.0.16
- Neuer Sensor 12V-Batterie (Rohwert in %), Batteriespannung veraltet; Laderate-Fallback.
