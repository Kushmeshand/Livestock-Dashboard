from typing import Any, Dict, List
from database import get_connection, utc_now
from pipeline import run_analysis_cycle

SCENARIO_PROFILES: Dict[int, Dict[str, Any]] = {
    1: {
        "name": "Normal animal behaviour",
        "surface_temp_c": 38.1,
        "activity_index": 42.0,
        "fsr_raw": 1450.0,
        "respiration_est_bpm": 26.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 44.0,
        "right_step": 43.0,
        "left_accel": 4.2,
        "right_accel": 4.1,
        "gyro": 45.0,
        "ambient_temp_c": 27.5,
        "humidity_pct": 58.0,
        "feed_consumed_g": 420.0,
        "water_consumed_g": 1800.0,
    },
    2: {
        "name": "Increased respiration-related indicators",
        "surface_temp_c": 38.5,
        "activity_index": 24.0,
        "fsr_raw": 2480.0,
        "respiration_est_bpm": 68.0,
        "cough_count": 1,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 25.0,
        "right_step": 24.0,
        "left_accel": 2.4,
        "right_accel": 2.3,
        "gyro": 28.0,
        "ambient_temp_c": 29.0,
        "humidity_pct": 62.0,
        "feed_consumed_g": 310.0,
        "water_consumed_g": 1600.0,
    },
    3: {
        "name": "Increased cough events",
        "surface_temp_c": 38.7,
        "activity_index": 26.0,
        "fsr_raw": 2150.0,
        "respiration_est_bpm": 46.0,
        "cough_count": 6,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 28.0,
        "right_step": 27.0,
        "left_accel": 3.0,
        "right_accel": 2.9,
        "gyro": 35.0,
        "ambient_temp_c": 28.0,
        "humidity_pct": 64.0,
        "feed_consumed_g": 280.0,
        "water_consumed_g": 1500.0,
    },
    4: {
        "name": "Reduced activity",
        "surface_temp_c": 38.2,
        "activity_index": 4.5,
        "fsr_raw": 1400.0,
        "respiration_est_bpm": 25.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 5.0,
        "right_step": 5.2,
        "left_accel": 0.9,
        "right_accel": 0.8,
        "gyro": 12.0,
        "ambient_temp_c": 26.5,
        "humidity_pct": 55.0,
        "feed_consumed_g": 220.0,
        "water_consumed_g": 1200.0,
    },
    5: {
        "name": "Left/right movement asymmetry",
        "surface_temp_c": 38.3,
        "activity_index": 22.0,
        "fsr_raw": 1520.0,
        "respiration_est_bpm": 29.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 52.0,
        "right_step": 18.0,
        "left_accel": 5.6,
        "right_accel": 1.7,
        "gyro": 54.0,
        "ambient_temp_c": 27.0,
        "humidity_pct": 57.0,
        "feed_consumed_g": 340.0,
        "water_consumed_g": 1650.0,
    },
    6: {
        "name": "Increased ambient temperature/humidity",
        "surface_temp_c": 39.6,
        "activity_index": 18.0,
        "fsr_raw": 2300.0,
        "respiration_est_bpm": 62.0,
        "cough_count": 1,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 20.0,
        "right_step": 19.0,
        "left_accel": 2.0,
        "right_accel": 2.0,
        "gyro": 22.0,
        "ambient_temp_c": 41.5,
        "humidity_pct": 78.0,
        "feed_consumed_g": 240.0,
        "water_consumed_g": 1900.0,
    },
    7: {
        "name": "Reduced feeding activity",
        "surface_temp_c": 38.2,
        "activity_index": 20.0,
        "fsr_raw": 1480.0,
        "respiration_est_bpm": 27.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 22.0,
        "right_step": 21.0,
        "left_accel": 2.2,
        "right_accel": 2.1,
        "gyro": 24.0,
        "ambient_temp_c": 27.0,
        "humidity_pct": 56.0,
        "feed_consumed_g": 45.0,
        "water_consumed_g": 1500.0,
    },
    8: {
        "name": "Reduced drinking measurements",
        "surface_temp_c": 38.6,
        "activity_index": 21.0,
        "fsr_raw": 1560.0,
        "respiration_est_bpm": 31.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 23.0,
        "right_step": 22.0,
        "left_accel": 2.3,
        "right_accel": 2.2,
        "gyro": 25.0,
        "ambient_temp_c": 32.0,
        "humidity_pct": 60.0,
        "feed_consumed_g": 300.0,
        "water_consumed_g": 220.0,
    },
    9: {
        "name": "Sensor disconnected",
        "surface_temp_c": None,
        "activity_index": 25.0,
        "fsr_raw": None,
        "respiration_est_bpm": None,
        "cough_count": None,
        "gps_lat": None,
        "gps_lon": None,
        "left_step": 24.0,
        "right_step": None,
        "left_accel": 2.5,
        "right_accel": None,
        "gyro": 30.0,
        "ambient_temp_c": None,
        "humidity_pct": None,
        "feed_consumed_g": 310.0,
        "water_consumed_g": None,
    },
    10: {
        "name": "Stale telemetry",
        "surface_temp_c": 38.1,
        "activity_index": 30.0,
        "fsr_raw": 1440.0,
        "respiration_est_bpm": 26.0,
        "cough_count": 0,
        "gps_lat": 28.6139,
        "gps_lon": 77.2090,
        "left_step": 30.0,
        "right_step": 30.0,
        "left_accel": 3.0,
        "right_accel": 3.0,
        "gyro": 30.0,
        "ambient_temp_c": 27.5,
        "humidity_pct": 58.0,
        "feed_consumed_g": 350.0,
        "water_consumed_g": 1600.0,
        "stale_flag": True,
    },
    11: {
        "name": "Missing GPS fix",
        "surface_temp_c": 38.1,
        "activity_index": 35.0,
        "fsr_raw": 1460.0,
        "respiration_est_bpm": 27.0,
        "cough_count": 0,
        "gps_lat": 0.0,
        "gps_lon": 0.0,
        "left_step": 35.0,
        "right_step": 34.0,
        "left_accel": 3.4,
        "right_accel": 3.3,
        "gyro": 32.0,
        "ambient_temp_c": 27.0,
        "humidity_pct": 57.0,
        "feed_consumed_g": 360.0,
        "water_consumed_g": 1600.0,
    },
    12: {
        "name": "Sudden movement/fall-like event",
        "surface_temp_c": 38.4,
        "activity_index": 88.0,
        "fsr_raw": 2200.0,
        "respiration_est_bpm": 42.0,
        "cough_count": 1,
        "gps_lat": 28.6142,
        "gps_lon": 77.2093,
        "left_step": 68.0,
        "right_step": 22.0,
        "left_accel": 26.5,
        "right_accel": 5.0,
        "gyro": 420.0,
        "ambient_temp_c": 28.0,
        "humidity_pct": 59.0,
        "feed_consumed_g": 290.0,
        "water_consumed_g": 1500.0,
    },
}


def inject_scenario(scenario_id: int, animal_id: str = "A01") -> Dict[str, Any]:
    if scenario_id not in SCENARIO_PROFILES:
        raise ValueError(f"Unknown scenario_id {scenario_id}. Choose 1..12.")

    prof = SCENARIO_PROFILES[scenario_id]
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()
    q_flag = "stale" if prof.get("stale_flag") else "valid"

    samples = [
        ("COL-A01-ESP32", "SEN-COL-TMP", "surface_temp_c", prof["surface_temp_c"], "C"),
        ("COL-A01-ESP32", "SEN-COL-MPU", "activity_index", prof["activity_index"], "index"),
        ("COL-A01-ESP32", "SEN-COL-FSR", "fsr_raw", prof["fsr_raw"], "adc"),
        ("COL-A01-ESP32", "SEN-COL-FSR", "respiration_est_bpm", prof["respiration_est_bpm"], "bpm"),
        ("COL-A01-ESP32", "SEN-COL-MIC", "cough_count", prof["cough_count"], "count"),
        ("COL-A01-ESP32", "SEN-COL-GPS", "gps_lat", prof["gps_lat"], "deg"),
        ("COL-A01-ESP32", "SEN-COL-GPS", "gps_lon", prof["gps_lon"], "deg"),
        ("LEG-A01-L", "SEN-LEGL-MPU", "left_step_activity", prof["left_step"], "index"),
        ("LEG-A01-L", "SEN-LEGL-MPU", "left_dynamic_accel", prof["left_accel"], "m/s2"),
        ("LEG-A01-L", "SEN-LEGL-MPU", "left_gyro_rate", prof["gyro"], "deg/s"),
        ("LEG-A01-R", "SEN-LEGR-MPU", "right_step_activity", prof["right_step"], "index"),
        ("LEG-A01-R", "SEN-LEGR-MPU", "right_dynamic_accel", prof["right_accel"], "m/s2"),
        ("FARM-UNIT-01", "SEN-FARM-DHT", "ambient_temp_c", prof["ambient_temp_c"], "C"),
        ("FARM-UNIT-01", "SEN-FARM-DHT", "ambient_humidity_pct", prof["humidity_pct"], "%"),
    ]

    for dev_id, sen_id, metric, val, unit in samples:
        flag = "missing" if val is None else q_flag
        cur.execute(
            """
            INSERT INTO telemetry_raw
            (animal_id, device_id, sensor_id, metric_name, raw_value, processed_value, unit, quality_flag, source_type, recorded_at, ingested_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'simulated', ?, ?)
            """,
            (animal_id, dev_id, sen_id, metric, val, val if flag == "valid" else None, unit, flag, now, now),
        )

    if prof.get("feed_consumed_g") is not None:
        cur.execute(
            """
            INSERT INTO feeding_sessions
            (animal_id, device_id, rfid_uid, hopper_start_g, hopper_end_g, feed_consumed_g, attribution_confidence, source_type, started_at, ended_at)
            VALUES (?, 'FARM-UNIT-01', 'RFID-A01', 1000.0, ?, ?, 0.85, 'simulated', ?, ?)
            """,
            (animal_id, 1000.0 - prof["feed_consumed_g"], prof["feed_consumed_g"], now, now),
        )

    if prof.get("water_consumed_g") is not None:
        cur.execute(
            """
            INSERT INTO drinking_measurements
            (animal_id, device_id, container_weight_g, water_consumed_g, status, source_type, recorded_at)
            VALUES (?, 'FARM-UNIT-01', 4500.0, ?, 'Simulated LoadCell', 'simulated', ?)
            """,
            (animal_id, prof["water_consumed_g"], now),
        )

    conn.commit()
    conn.close()

    cycle = run_analysis_cycle(animal_id=animal_id, source_type="simulated", poll_blynk=False)
    return {"scenario_id": scenario_id, "scenario_name": prof["name"], "cycle": cycle}


def run_all_12_scenarios(animal_id: str = "A01") -> List[Dict[str, Any]]:
    outputs = []
    for sid in range(1, 13):
        res = inject_scenario(sid, animal_id=animal_id)
        outputs.append({
            "scenario_id": sid,
            "name": res["scenario_name"],
            "overall_level": res["cycle"]["risks"]["overall_level"],
            "overall_score": res["cycle"]["risks"]["overall_score"],
            "confidence": res["cycle"]["features"]["data_confidence"],
            "alerts_created": len(res["cycle"]["alerts_created"]),
        })
    return outputs