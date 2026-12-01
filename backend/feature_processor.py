import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import numpy as np

from config import ALIGNMENT_WINDOW_SECONDS
from database import get_connection, utc_now


def compute_thi(temp_c: Optional[float], humidity_pct: Optional[float]) -> Optional[float]:
    """Standard Temperature-Humidity Index (THI) for livestock thermal environment."""
    if temp_c is None or humidity_pct is None:
        return None
    thi = (1.8 * temp_c + 32.0) - ((0.55 - 0.0055 * humidity_pct) * (1.8 * temp_c - 26.0))
    return round(thi, 2)


def smooth_series(values: List[float]) -> Optional[float]:
    if not values:
        return None
    arr = np.array(values, dtype=float)
    if len(arr) >= 4:
        med = np.median(arr)
        mad = np.median(np.abs(arr - med)) or 1.0
        filtered = arr[np.abs(arr - med) <= 3.5 * mad]
        if len(filtered) > 0:
            arr = filtered
    return round(float(np.mean(arr)), 4)


def align_and_extract_window(
    animal_id: str,
    source_type: str = "actual",
    window_seconds: int = ALIGNMENT_WINDOW_SECONDS,
) -> Dict[str, Any]:
    """
    GAP 2, 3 & 5:
    - Aligns multi-device telemetry within a configurable time window.
    - Filters noise/outliers while keeping raw vs processed values distinct.
    - Tracks contributing vs missing modalities and computes data confidence.
    """
    conn = get_connection()
    cur = conn.cursor()
    now_dt = datetime.now(timezone.utc)
    start_dt = now_dt - timedelta(seconds=window_seconds)
    window_start = start_dt.isoformat().replace("+00:00", "Z")
    window_end = now_dt.isoformat().replace("+00:00", "Z")

    rows = cur.execute(
        """
        SELECT metric_name, processed_value, quality_flag
        FROM telemetry_raw
        WHERE animal_id = ? AND source_type = ? AND recorded_at >= ? AND quality_flag = 'valid'
        ORDER BY id ASC
        """,
        (animal_id, source_type, window_start),
    ).fetchall()

    grouped: Dict[str, List[float]] = {}
    for r in rows:
        if r["processed_value"] is not None:
            grouped.setdefault(r["metric_name"], []).append(float(r["processed_value"]))

    surface_temp = smooth_series(grouped.get("surface_temp_c", []))
    activity_idx = smooth_series(grouped.get("activity_index", []))
    resp_bpm = smooth_series(grouped.get("respiration_est_bpm", []))
    cough_vals = grouped.get("cough_count", [])
    cough_count = int(max(cough_vals)) if cough_vals else None

    left_step = smooth_series(grouped.get("left_step_activity", []))
    right_step = smooth_series(grouped.get("right_step_activity", []))
    left_accel = smooth_series(grouped.get("left_dynamic_accel", []))
    right_accel = smooth_series(grouped.get("right_dynamic_accel", []))
    left_gyro = smooth_series(grouped.get("left_gyro_rate", []))
    right_gyro = smooth_series(grouped.get("right_gyro_rate", []))

    accel_vals = [v for v in [left_accel, right_accel] if v is not None]
    accel_mag = round(float(np.mean(accel_vals)), 4) if accel_vals else None
    all_leg_raw = grouped.get("left_dynamic_accel", []) + grouped.get("right_dynamic_accel", [])
    accel_var = round(float(np.var(all_leg_raw)), 4) if len(all_leg_raw) >= 2 else None
    gyro_vals = [v for v in [left_gyro, right_gyro] if v is not None]
    gyro_mag = round(float(np.mean(gyro_vals)), 4) if gyro_vals else None

    gait_asym = None
    if left_step is not None and right_step is not None:
        denom = max((left_step + right_step) / 2.0, 1.0)
        gait_asym = round(abs(left_step - right_step) / denom * 100.0, 2)

    gps_lat = grouped["gps_lat"][-1] if grouped.get("gps_lat") else None
    gps_lon = grouped["gps_lon"][-1] if grouped.get("gps_lon") else None
    gps_valid = 1 if (gps_lat is not None and gps_lon is not None and not (gps_lat == 0.0 and gps_lon == 0.0)) else 0

    amb_temp = smooth_series(grouped.get("ambient_temp_c", []))
    amb_hum = smooth_series(grouped.get("ambient_humidity_pct", []))
    thi = compute_thi(amb_temp, amb_hum)

    # Track modality availability & confidence (Gap 2 & Gap 5)
    modality_checks = {
        "collar_temp": surface_temp is not None,
        "collar_activity": activity_idx is not None,
        "collar_respiration": resp_bpm is not None,
        "collar_audio": cough_count is not None,
        "collar_gps": gps_valid == 1,
        "left_leg_imu": left_step is not None,
        "right_leg_imu": right_step is not None,
        "farm_environment": amb_temp is not None and amb_hum is not None,
        "rfid_feeder": bool(grouped.get("hopper_weight_g")),
        "drinking_hx711": bool(grouped.get("water_container_weight_g")),
    }
    contributing = [k for k, ok in modality_checks.items() if ok]
    missing = [k for k, ok in modality_checks.items() if not ok]
    confidence = round((len(contributing) / float(len(modality_checks))) * 100.0, 1)

    cur.execute(
        """
        INSERT INTO processed_features (
            animal_id, window_start, window_end, surface_temp_c, activity_index,
            accel_mag, accel_var, gyro_mag, respiration_est_bpm, cough_count,
            left_step_activity, right_step_activity, gait_asymmetry_pct,
            gps_lat, gps_lon, gps_valid, ambient_temp_c, ambient_humidity_pct, thi,
            contributing_modalities, missing_modalities, data_confidence, source_type
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            animal_id,
            window_start,
            window_end,
            surface_temp,
            activity_idx,
            accel_mag,
            accel_var,
            gyro_mag,
            resp_bpm,
            cough_count,
            left_step,
            right_step,
            gait_asym,
            gps_lat,
            gps_lon,
            gps_valid,
            amb_temp,
            amb_hum,
            thi,
            json.dumps(contributing),
            json.dumps(missing),
            confidence,
            source_type,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "animal_id": animal_id,
        "window_start": window_start,
        "window_end": window_end,
        "surface_temp_c": surface_temp,
        "activity_index": activity_idx,
        "accel_mag": accel_mag,
        "accel_var": accel_var,
        "gyro_mag": gyro_mag,
        "respiration_est_bpm": resp_bpm,
        "cough_count": cough_count,
        "left_step_activity": left_step,
        "right_step_activity": right_step,
        "gait_asymmetry_pct": gait_asym,
        "gps_lat": gps_lat,
        "gps_lon": gps_lon,
        "gps_valid": gps_valid,
        "ambient_temp_c": amb_temp,
        "ambient_humidity_pct": amb_hum,
        "thi": thi,
        "contributing_modalities": contributing,
        "missing_modalities": missing,
        "data_confidence": confidence,
        "source_type": source_type,
    }