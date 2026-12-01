import json
from typing import Any, Dict, List, Optional
from config import MODEL_VERSION
from database import get_connection, utc_now

CONDITION_WEIGHTS = {
    "Lameness Risk": 0.16,
    "Heat Stress Risk": 0.16,
    "Respiratory Risk": 0.16,
    "Temperature Risk": 0.14,
    "Appetite Change Risk": 0.12,
    "Water Intake Risk": 0.08,
    "Abnormal Resting Risk": 0.10,
    "Isolation Behaviour Risk": 0.08,
}


def _score_to_level(score: Optional[float], pending: bool = False) -> str:
    if pending:
        return "Pending"
    if score is None:
        return "Insufficient Data"
    if score >= 65.0:
        return "High"
    if score >= 35.0:
        return "Moderate"
    return "Low"


def evaluate_all_conditions(
    animal_id: str,
    features: Dict[str, Any],
    baselines: Dict[str, Any],
    ml_result: Dict[str, Any],
    source_type: str = "actual",
) -> Dict[str, Any]:
    """
    Evaluates all 8 health and welfare risk categories independently and stores
    versioned records in SQLite. Risk scores (0-100) represent multi-sensor anomaly
    risk indices, NOT clinical disease probabilities.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()

    temp = features.get("surface_temp_c")
    act = features.get("activity_index")
    resp = features.get("respiration_est_bpm")
    cough = features.get("cough_count")
    left_s = features.get("left_step_activity")
    right_s = features.get("right_step_activity")
    asym = features.get("gait_asymmetry_pct")
    thi = features.get("thi")
    amb_t = features.get("ambient_temp_c")
    amb_h = features.get("ambient_humidity_pct")
    gps_valid = features.get("gps_valid", 0)
    gps_lat = features.get("gps_lat")
    gps_lon = features.get("gps_lon")
    base_conf = float(features.get("data_confidence", 50.0))

    # Fetch recent feeding and drinking context
    feed_row = cur.execute(
        """
        SELECT feed_consumed_g, hopper_end_g FROM feeding_sessions
        WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 1
        """,
        (animal_id, source_type),
    ).fetchone()
    water_sensor = cur.execute("SELECT is_wired FROM sensors WHERE sensor_id = 'SEN-FARM-WATER'").fetchone()
    water_wired = bool(water_sensor and water_sensor["is_wired"] == 1)
    water_row = cur.execute(
        """
        SELECT water_consumed_g, container_weight_g FROM drinking_measurements
        WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 1
        """,
        (animal_id, source_type),
    ).fetchone()

    conditions: List[Dict[str, Any]] = []

    # 1. Lameness Risk
    if asym is None and (left_s is None or right_s is None):
        conditions.append({
            "condition_name": "Lameness Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 20.0,
            "evidence": {"status": "Left and/or Right leg IMU missing"},
            "contributing_features": [],
            "action": "Verify Left and Right ESP8266 leg bands are online and strapped securely.",
        })
    else:
        score = min(100.0, round(float(asym) * 2.1 + (15.0 if (act is not None and act < 20.0) else 0.0), 1))
        conditions.append({
            "condition_name": "Lameness Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": round(min(100.0, base_conf + 15.0), 1),
            "evidence": {
                "left_step_activity": left_s,
                "right_step_activity": right_s,
                "gait_asymmetry_pct": asym,
                "collar_activity": act,
            },
            "contributing_features": ["gait_asymmetry_pct", "left_step_activity", "right_step_activity"],
            "action": "Inspect hooves and hind limbs for swelling, stone lodging, or uneven weight-bearing.",
        })

    # 2. Heat Stress Risk
    if thi is None and resp is None and temp is None:
        conditions.append({
            "condition_name": "Heat Stress Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 20.0,
            "evidence": {"status": "DHT22 environment and thermal sensors unavailable"},
            "contributing_features": [],
            "action": "Check Farm_Unit_01 DHT22 and Collar DS18B20 connectivity.",
        })
    else:
        thi_pts = max(0.0, (float(thi) - 72.0) * 3.5) if thi is not None else 0.0
        resp_pts = max(0.0, (float(resp) - 35.0) * 1.1) if resp is not None else 0.0
        temp_pts = max(0.0, (float(temp) - 38.8) * 15.0) if temp is not None else 0.0
        score = min(100.0, round(thi_pts + resp_pts + temp_pts, 1))
        conditions.append({
            "condition_name": "Heat Stress Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {"thi": thi, "ambient_temp_c": amb_t, "ambient_humidity_pct": amb_h, "respiration_est_bpm": resp, "surface_temp_c": temp},
            "contributing_features": ["thi", "respiration_est_bpm", "surface_temp_c"],
            "action": "Increase barn ventilation/misting and provide cool shade and fresh drinking water.",
        })

    # 3. Respiratory Risk
    if resp is None and cough is None:
        conditions.append({
            "condition_name": "Respiratory Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 20.0,
            "evidence": {"status": "FSR402 respiration and INMP441 acoustic sensors missing"},
            "contributing_features": [],
            "action": "Verify FSR402 chest strap tension and INMP441 I2S microphone wiring.",
        })
    else:
        resp_pts = max(0.0, (float(resp) - 32.0) * 1.6) if resp is not None else 0.0
        cough_pts = float(cough) * 14.0 if cough is not None else 0.0
        score = min(100.0, round(resp_pts + cough_pts, 1))
        conditions.append({
            "condition_name": "Respiratory Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {"respiration_est_bpm": resp, "cough_count": cough, "activity_index": act},
            "contributing_features": ["respiration_est_bpm", "cough_count"],
            "action": "Monitor breathing effort and nasal discharge; isolate and consult veterinarian if coughing persists.",
        })

    # 4. Temperature Risk (Surface/Contact Temp vs Individual Baseline)
    if temp is None:
        conditions.append({
            "condition_name": "Temperature Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 20.0,
            "evidence": {"status": "DS18B20 surface temperature reading missing"},
            "contributing_features": [],
            "action": "Check DS18B20 collar probe skin contact and GPIO4 pull-up resistor.",
        })
    else:
        t_base = baselines.get("surface_temp_c", {})
        ref_med = t_base.get("median") if t_base.get("status") == "Ready" else 38.0
        delta = abs(float(temp) - float(ref_med))
        score = min(100.0, round(max(0.0, (delta - 0.4) * 38.0), 1))
        conditions.append({
            "condition_name": "Temperature Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {
                "surface_temp_c": temp,
                "baseline_median_c": ref_med,
                "deviation_c": round(float(temp) - float(ref_med), 2),
                "sensor_note": "DS18B20 measures surface/contact temperature, not validated core body temperature.",
            },
            "contributing_features": ["surface_temp_c"],
            "action": "Verify skin contact and confirm rectal core temperature manually before treatment.",
        })

    # 5. Appetite Change Risk
    if not feed_row and "rfid_feeder" not in features.get("contributing_modalities", []):
        conditions.append({
            "condition_name": "Appetite Change Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 25.0,
            "evidence": {"status": "No recent RFID feeding session recorded"},
            "contributing_features": [],
            "action": "Verify MFRC522 RFID tag scan and hopper HX711 load cell calibration.",
        })
    else:
        consumed = float(feed_row["feed_consumed_g"]) if feed_row and feed_row["feed_consumed_g"] is not None else 250.0
        score = min(100.0, round(max(0.0, (250.0 - consumed) * 0.35), 1))
        conditions.append({
            "condition_name": "Appetite Change Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {"last_session_consumed_g": consumed, "hopper_remaining_g": dict(feed_row).get("hopper_end_g") if feed_row else None},
            "contributing_features": ["feed_consumed_g"],
            "action": "Check feed trough freshness, rumination activity, and individual feeding frequency.",
        })

    # 6. Water Intake Risk (Separate Load Cell + HX711 ONLY — Pending until wired)
    if not water_wired and source_type == "actual":
        conditions.append({
            "condition_name": "Water Intake Risk",
            "risk_level": "Pending",
            "risk_score": None,
            "confidence": 0.0,
            "evidence": {"status": "Pending HW — Separate drinking Load Cell + HX711 not yet wired (no ZJ-S201 flow sensor)."},
            "contributing_features": [],
            "action": "Wire separate drinking trough Load Cell + HX711 to GPIO25/26 and mark sensor wired.",
        })
    else:
        w_consumed = float(water_row["water_consumed_g"]) if water_row and water_row["water_consumed_g"] is not None else 1500.0
        score = min(100.0, round(max(0.0, (1500.0 - w_consumed) * 0.055), 1))
        conditions.append({
            "condition_name": "Water Intake Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {"water_consumed_g": w_consumed, "sensor": "Load Cell + HX711 Only"},
            "contributing_features": ["water_consumed_g"],
            "action": "Inspect water trough cleanliness, refill level, and hydration status.",
        })

    # 7. Abnormal Resting Risk
    if act is None:
        conditions.append({
            "condition_name": "Abnormal Resting Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 20.0,
            "evidence": {"status": "Collar activity index unavailable"},
            "contributing_features": [],
            "action": "Check Collar MPU6050 I2C wiring.",
        })
    else:
        low_act_pts = max(0.0, (22.0 - float(act)) * 3.8)
        leg_inact_pts = 15.0 if (left_s is not None and right_s is not None and (left_s + right_s) < 15.0) else 0.0
        score = min(100.0, round(low_act_pts + leg_inact_pts, 1))
        conditions.append({
            "condition_name": "Abnormal Resting Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": base_conf,
            "evidence": {"activity_index": act, "left_step_activity": left_s, "right_step_activity": right_s},
            "contributing_features": ["activity_index", "left_step_activity", "right_step_activity"],
            "action": "Observe posture and standing reluctance; evaluate for lameness, fever, or metabolic fatigue.",
        })

    # 8. Isolation Behaviour Risk
    if not gps_valid or gps_lat is None or gps_lon is None:
        conditions.append({
            "condition_name": "Isolation Behaviour Risk",
            "risk_level": "Insufficient Data",
            "risk_score": None,
            "confidence": 15.0,
            "evidence": {"status": "No valid NEO-6M GPS fix or herd reference available"},
            "contributing_features": [],
            "action": "Ensure outdoor sky view for NEO-6M GPS lock before evaluating herd proximity.",
        })
    else:
        # Compare against farm reference centroid (28.6139, 77.2090) in meters approximation
        dist_m = round(((float(gps_lat) - 28.6139) ** 2 + (float(gps_lon) - 77.2090) ** 2) ** 0.5 * 111139.0, 1)
        score = min(100.0, round(max(0.0, (dist_m - 40.0) * 0.45) + (15.0 if (act is not None and act < 15.0) else 0.0), 1))
        conditions.append({
            "condition_name": "Isolation Behaviour Risk",
            "risk_level": _score_to_level(score),
            "risk_score": score,
            "confidence": round(base_conf * 0.85, 1),
            "evidence": {"gps_lat": gps_lat, "gps_lon": gps_lon, "herd_anchor_distance_m": dist_m, "activity_index": act},
            "contributing_features": ["gps_lat", "gps_lon", "activity_index"],
            "action": "Locate animal via GPS map and check if self-isolation is linked to calving, pain, or illness.",
        })

    # Compute documented weighted overall risk index across active scored conditions
    weighted_sum = 0.0
    active_weight = 0.0
    for c in conditions:
        cur.execute(
            """
            INSERT INTO condition_risks
            (animal_id, condition_name, risk_level, risk_score, confidence, evidence_json, contributing_features, model_version, source_type, evaluated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                animal_id,
                c["condition_name"],
                c["risk_level"],
                c["risk_score"],
                c["confidence"],
                json.dumps(c["evidence"]),
                json.dumps(c["contributing_features"]),
                MODEL_VERSION,
                source_type,
                now,
            ),
        )
        if c["risk_score"] is not None:
            w = CONDITION_WEIGHTS.get(c["condition_name"], 0.1)
            weighted_sum += float(c["risk_score"]) * w
            active_weight += w

    overall_score = round(weighted_sum / active_weight, 1) if active_weight > 0 else 0.0
    if any(c["risk_level"] == "High" for c in conditions) or overall_score >= 65.0:
        overall_level = "High"
    elif any(c["risk_level"] == "Moderate" for c in conditions) or overall_score >= 35.0:
        overall_level = "Moderate"
    elif active_weight == 0:
        overall_level = "Insufficient Data"
    else:
        overall_level = "Low"

    conn.commit()
    conn.close()

    return {
        "animal_id": animal_id,
        "overall_score": overall_score,
        "overall_level": overall_level,
        "model_version": MODEL_VERSION,
        "score_methodology": "Normalized weighted aggregation across active non-pending condition modules (0-100 risk index, not disease probability).",
        "conditions": conditions,
        "evaluated_at": now,
    }