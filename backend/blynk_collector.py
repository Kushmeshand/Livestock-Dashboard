import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import requests

from config import (
    BLYNK_SERVER,
    BLYNK_COLLAR_TOKEN,
    BLYNK_LEG_LEFT_TOKEN,
    BLYNK_LEG_RIGHT_TOKEN,
    BLYNK_FARM_TOKEN,
    DEFAULT_ANIMAL_ID,
    STALE_THRESHOLD_SECONDS,
)
from database import get_connection, utc_now

logger = logging.getLogger("blynk_collector")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

TOKEN_MAP = {
    "COL-A01-ESP32": BLYNK_COLLAR_TOKEN,
    "LEG-A01-L": BLYNK_LEG_LEFT_TOKEN,
    "LEG-A01-R": BLYNK_LEG_RIGHT_TOKEN,
    "FARM-UNIT-01": BLYNK_FARM_TOKEN,
}

# Physical plausibility bounds for raw sensor validation
VALID_RANGES = {
    "surface_temp_c": (20.0, 46.0),
    "activity_index": (0.0, 100.0),
    "fsr_raw": (0.0, 4095.0),
    "respiration_est_bpm": (5.0, 120.0),
    "cough_count": (0.0, 100.0),
    "gps_lat": (-90.0, 90.0),
    "gps_lon": (-180.0, 180.0),
    "dynamic_accel": (0.0, 50.0),
    "gyro_rate": (0.0, 2000.0),
    "step_activity": (0.0, 100.0),
    "ambient_temp_c": (-10.0, 60.0),
    "ambient_humidity_pct": (0.0, 100.0),
    "hopper_weight_g": (0.0, 50000.0),
    "feed_consumed_g": (0.0, 20000.0),
    "water_container_weight_g": (0.0, 100000.0),
    "water_consumed_g": (0.0, 50000.0),
}


def validate_reading(metric: str, raw_val: Any) -> Dict[str, Any]:
    if raw_val is None or raw_val == "":
        return {"raw": None, "processed": None, "quality": "missing"}
    try:
        val = float(raw_val)
    except (ValueError, TypeError):
        return {"raw": None, "processed": None, "quality": "missing"}

    if metric in VALID_RANGES:
        lo, hi = VALID_RANGES[metric]
        if val < lo or val > hi:
            return {"raw": val, "processed": None, "quality": "noisy"}

    return {"raw": val, "processed": round(val, 4), "quality": "valid"}


def fetch_blynk_all(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    try:
        resp = requests.get(f"{BLYNK_SERVER}/external/api/getAll", params={"token": token}, timeout=5)
        if resp.status_code == 200:
            return resp.json()
        logger.warning(f"Blynk getAll returned HTTP {resp.status_code}")
    except requests.RequestException as exc:
        logger.warning(f"Blynk connection error: {exc}")
    return None


def check_device_online(token: str) -> bool:
    if not token:
        return False
    try:
        resp = requests.get(f"{BLYNK_SERVER}/external/api/isHardwareConnected", params={"token": token}, timeout=4)
        if resp.status_code == 200:
            return str(resp.text).strip().lower() == "true"
    except requests.RequestException:
        pass
    return False


def poll_all_devices(animal_id: str = DEFAULT_ANIMAL_ID) -> Dict[str, Any]:
    """
    Polls all 4 Blynk devices, updates device heartbeats, validates readings,
    and stores atomic actual telemetry rows in SQLite without fabricating missing values.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()

    device_states: Dict[str, Any] = {}
    parsed_metrics: Dict[str, Any] = {}

    for dev_id, token in TOKEN_MAP.items():
        hw_online = check_device_online(token)
        payload = fetch_blynk_all(token)

        if hw_online:
            cur.execute(
                "UPDATE devices SET status = 'online', last_seen_at = ? WHERE device_id = ?",
                (now, dev_id),
            )
            status = "online"
        else:
            row = cur.execute("SELECT last_seen_at FROM devices WHERE device_id = ?", (dev_id,)).fetchone()
            last_seen = row["last_seen_at"] if row else None
            status = "offline"
            if last_seen:
                try:
                    dt_last = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
                    age_s = (datetime.now(timezone.utc) - dt_last).total_seconds()
                    if age_s > STALE_THRESHOLD_SECONDS:
                        status = "stale"
                except ValueError:
                    pass
            cur.execute("UPDATE devices SET status = ? WHERE device_id = ?", (status, dev_id))

        device_states[dev_id] = {
            "status": status,
            "hw_connected": hw_online,
            "has_payload": payload is not None,
        }

        if not payload:
            continue

        # Map device-specific pins to canonical metrics
        if dev_id == "COL-A01-ESP32":
            pin_specs = [
                ("SEN-COL-TMP", "surface_temp_c", payload.get("v1"), "C"),
                ("SEN-COL-MPU", "activity_index", payload.get("v2"), "index"),
                ("SEN-COL-FSR", "fsr_raw", payload.get("v3"), "adc"),
                ("SEN-COL-FSR", "respiration_est_bpm", payload.get("v4"), "bpm"),
                ("SEN-COL-MIC", "cough_count", payload.get("v5"), "count"),
                ("SEN-COL-GPS", "gps_lat", payload.get("v6"), "deg"),
                ("SEN-COL-GPS", "gps_lon", payload.get("v7"), "deg"),
            ]
        elif dev_id == "LEG-A01-L":
            pin_specs = [
                ("SEN-LEGL-MPU", "left_dynamic_accel", payload.get("v1"), "m/s2"),
                ("SEN-LEGL-MPU", "left_gyro_rate", payload.get("v2"), "deg/s"),
                ("SEN-LEGL-MPU", "left_step_activity", payload.get("v3"), "index"),
            ]
        elif dev_id == "LEG-A01-R":
            pin_specs = [
                ("SEN-LEGR-MPU", "right_dynamic_accel", payload.get("v1"), "m/s2"),
                ("SEN-LEGR-MPU", "right_gyro_rate", payload.get("v2"), "deg/s"),
                ("SEN-LEGR-MPU", "right_step_activity", payload.get("v3"), "index"),
            ]
        else:  # FARM-UNIT-01
            pin_specs = [
                ("SEN-FARM-DHT", "ambient_temp_c", payload.get("v1"), "C"),
                ("SEN-FARM-DHT", "ambient_humidity_pct", payload.get("v2"), "%"),
                ("SEN-FARM-FEED", "hopper_weight_g", payload.get("v5"), "g"),
                ("SEN-FARM-FEED", "feed_consumed_g", payload.get("v6"), "g"),
                ("SEN-FARM-WATER", "water_container_weight_g", payload.get("v9"), "g"),
                ("SEN-FARM-WATER", "water_consumed_g", payload.get("v10"), "g"),
            ]

        for sensor_id, metric, raw_val, unit in pin_specs:
            # Drinking HX711 remains pending_hw unless sensor is explicitly marked wired
            if sensor_id == "SEN-FARM-WATER":
                s_row = cur.execute("SELECT is_wired FROM sensors WHERE sensor_id = ?", (sensor_id,)).fetchone()
                if not s_row or s_row["is_wired"] == 0:
                    parsed_metrics[metric] = {"raw": None, "processed": None, "quality": "pending_hw"}
                    continue

            checked = validate_reading(metric, raw_val)
            # Mark quality as stale if hardware is disconnected so old cached cloud values are never treated as live
            if not hw_online and checked["quality"] == "valid":
                checked["quality"] = "stale"

            parsed_metrics[metric] = checked
            cur.execute(
                """
                INSERT INTO telemetry_raw
                (animal_id, device_id, sensor_id, metric_name, raw_value, processed_value, unit, quality_flag, source_type, recorded_at, ingested_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'actual', ?, ?)
                """,
                (
                    animal_id,
                    dev_id,
                    sensor_id,
                    metric,
                    checked["raw"],
                    checked["processed"],
                    unit,
                    checked["quality"],
                    now,
                    now,
                ),
            )

    conn.commit()
    conn.close()
    return {"timestamp": now, "devices": device_states, "metrics": parsed_metrics}


def push_blynk_summary(pin_updates: Dict[str, Any]) -> bool:
    """Pushes evaluated AI risk summaries (V10-V17) back to Collar template."""
    if not BLYNK_COLLAR_TOKEN or not pin_updates:
        return False
    params = {"token": BLYNK_COLLAR_TOKEN}
    params.update(pin_updates)
    try:
        resp = requests.get(f"{BLYNK_SERVER}/external/api/batch/update", params=params, timeout=5)
        return resp.status_code == 200
    except requests.RequestException:
        return False