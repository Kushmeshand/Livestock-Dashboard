\# DATA\_ARCHITECTURE.md — Unified Multi-Device Telemetry \& SQLite Schema



\## 1. Core Data Governance Rules

1\. \*\*Animal-Centric Association:\*\* All 4 hardware nodes map to `animal\_id` (`A01`) via `device\_animal\_map` while preserving independent `device\_id` and `limb\_side` (`left` / `right`) identities.

2\. \*\*Actual vs. Simulated Separation:\*\* Every telemetry, feature, risk, and alert record carries `source\_type` (`'actual'` or `'simulated'`). Simulated records are strictly excluded from actual baselines and cross-condition validation metrics unless explicitly queried in simulation mode.

3\. \*\*Timezone-Aware Timestamps:\*\* All timestamps use ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SS.ffffffZ`).

4\. \*\*Explicit Missing \& Stale Handling:\*\* Missing readings are stored as `NULL` with `quality\_flag` (`'valid'`, `'noisy'`, `'stale'`, `'missing'`, `'pending\_hw'`). Old readings are never silently recycled as live values.

5\. \*\*Sensor Honesty Constraints:\*\*

&#x20;  - `DS18B20` is stored strictly as `surface\_temp\_c` (surface/contact temperature, not core body temperature).

&#x20;  - `FSR402` is stored as `fsr\_raw` and `respiration\_est\_bpm` (respiration-related indicator, not clinical diagnosis).

&#x20;  - Drinking station uses separate \*\*Load Cell + HX711 ONLY\*\* (`water\_container\_weight\_g`, `water\_consumed\_g`) and remains `pending\_hw` until physically wired.



\## 2. Entity-Relationship Overview

```text

animals (1) ◄─── (N) device\_animal\_map (N) ───► (1) devices

&#x20;  │                                                 │

&#x20;  ├──► telemetry\_raw (device\_id, sensor\_id, source\_type, quality\_flag)

&#x20;  ├──► processed\_features (aligned 30s window, raw vs filtered, confidence)

&#x20;  ├──► individual\_baselines (rolling IQR/mean/std, learning\_progress\_pct)

&#x20;  ├──► condition\_risks (8 risk categories, score 0-100, severity, model\_version)

&#x20;  ├──► explainable\_alerts (evidence JSON, action, acknowledged, resolved)

&#x20;  ├──► behaviour\_events (event\_type, duration\_s, severity, recovery\_status)

&#x20;  ├──► feeding\_sessions (rfid\_uid, hopper\_start\_g, hopper\_end\_g, consumed\_g)

&#x20;  ├──► drinking\_measurements (container\_weight\_g, consumed\_g, status)

&#x20;  └──► environmental\_readings (ambient\_temp\_c, humidity\_pct, thi)

