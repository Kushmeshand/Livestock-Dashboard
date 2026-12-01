\# TEST\_REPORT.md — Simulation \& Integration Verification



\## 1. Scope \& Data Isolation

\- All 12 required simulation scenarios are executed under `source\_type='simulated'` and remain strictly isolated from `source\_type='actual'`.

\- No sensor values, GPS fixes, or model accuracy numbers are fabricated.



\## 2. Simulated Scenarios Covered (1–12)

1\. Normal animal behaviour

2\. Increased respiration-related indicators

3\. Increased cough events

4\. Reduced activity

5\. Left/right movement asymmetry

6\. Increased ambient temperature/humidity

7\. Reduced feeding activity

8\. Reduced drinking measurements

9\. Sensor disconnected

10\. Stale telemetry

11\. Missing GPS fix

12\. Sudden movement/fall-like event



\## 3. Known Limitations

\- Physical hardware bench/farm testing, DS18B20 vs. rectal temperature validation, FSR402 respiration calibration, and drinking-station HX711 wiring are performed separately on hardware.

