import json
from typing import Any, Dict, List, Optional
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from config import MODEL_VERSION
from database import get_connection, utc_now

ML_FEATURES = [
    "surface_temp_c",
    "activity_index",
    "respiration_est_bpm",
    "gait_asymmetry_pct",
]


def detect_behaviour_and_anomaly(
    animal_id: str,
    features: Dict[str, Any],
    baselines: Dict[str, Any],
    source_type: str = "actual",
) -> Dict[str, Any]:
    """
    GAP 7: Detects behavioural anomalies using Isolation Forest (when sufficient history exists)
    paired with transparent domain rules. Never fabricates fall or aggression labels without evidence.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()

    events_detected: List[Dict[str, Any]] = []
    act = features.get("activity_index")
    asym = features.get("gait_asymmetry_pct")
    accel_mag = features.get("accel_mag")
    gyro_mag = features.get("gyro_mag")

    # 1. Unusual inactivity / abnormal resting check
    if act is not None and act < 8.0:
        events_detected.append({
            "event_type": "Unusual Inactivity / Prolonged Resting",
            "severity": "Moderate",
            "evidence": {"activity_index": act, "threshold": 8.0},
        })

    # 2. Excessive movement check
    if act is not None and act > 85.0:
        events_detected.append({
            "event_type": "Excessive Movement / Restlessness",
            "severity": "Moderate",
            "evidence": {"activity_index": act, "threshold": 85.0},
        })

    # 3. Sudden high-impact movement spike (labelled strictly as sudden motion, NOT unverified fall/aggression)
    if accel_mag is not None and gyro_mag is not None and accel_mag > 22.0 and gyro_mag > 350.0:
        events_detected.append({
            "event_type": "Sudden High-Impact Motion Spike",
            "severity": "High",
            "evidence": {"accel_mag": accel_mag, "gyro_mag": gyro_mag},
        })

    # 4. Bilateral gait asymmetry event
    if asym is not None and asym > 25.0:
        events_detected.append({
            "event_type": "Left/Right Gait Asymmetry",
            "severity": "High" if asym > 40.0 else "Moderate",
            "evidence": {
                "gait_asymmetry_pct": asym,
                "left_step_activity": features.get("left_step_activity"),
                "right_step_activity": features.get("right_step_activity"),
            },
        })

    # 5. Isolation Forest multivariate anomaly check on historical windows
    rows = cur.execute(
        """
        SELECT surface_temp_c, activity_index, respiration_est_bpm, gait_asymmetry_pct
        FROM processed_features
        WHERE animal_id = ? AND source_type = ?
          AND surface_temp_c IS NOT NULL AND activity_index IS NOT NULL
        ORDER BY id DESC LIMIT 150
        """,
        (animal_id, source_type),
    ).fetchall()

    iso_anomaly = False
    iso_score = 0.0
    feature_contributions: Dict[str, float] = {}

    cur_vec = [
        features.get("surface_temp_c"),
        features.get("activity_index"),
        features.get("respiration_est_bpm") if features.get("respiration_est_bpm") is not None else 28.0,
        features.get("gait_asymmetry_pct") if features.get("gait_asymmetry_pct") is not None else 5.0,
    ]

    if len(rows) >= 20 and cur_vec[0] is not None and cur_vec[1] is not None:
        X = np.array(
            [
                [
                    float(r["surface_temp_c"]),
                    float(r["activity_index"]),
                    float(r["respiration_est_bpm"]) if r["respiration_est_bpm"] is not None else 28.0,
                    float(r["gait_asymmetry_pct"]) if r["gait_asymmetry_pct"] is not None else 5.0,
                ]
                for r in rows
            ],
            dtype=float,
        )
        clf = IsolationForest(n_estimators=100, contamination=0.1, random_state=42)
        clf.fit(X)
        x_cur = np.array([cur_vec], dtype=float)
        pred = int(clf.predict(x_cur)[0])
        raw_score = float(clf.decision_function(x_cur)[0])
        iso_score = round(max(0.0, min(100.0, (0.5 - raw_score) * 100.0)), 1)
        iso_anomaly = pred == -1

        # Transparent standardized feature attribution relative to training distribution
        means = np.mean(X, axis=0)
        stds = np.maximum(np.std(X, axis=0), 1e-3)
        z_devs = np.abs((x_cur[0] - means) / stds)
        total_z = float(np.sum(z_devs)) or 1.0
        for idx, fname in enumerate(ML_FEATURES):
            feature_contributions[fname] = round(float(z_devs[idx] / total_z) * 100.0, 1)

    for ev in events_detected:
        cur.execute(
            """
            INSERT INTO behaviour_events
            (animal_id, event_type, severity, anomaly_score, duration_seconds, evidence_json, recovery_status, source_type, started_at)
            VALUES (?, ?, ?, ?, 30, ?, 'Monitoring', ?, ?)
            """,
            (
                animal_id,
                ev["event_type"],
                ev["severity"],
                iso_score,
                json.dumps(ev["evidence"]),
                source_type,
                now,
            ),
        )

    conn.commit()
    conn.close()

    return {
        "model_version": MODEL_VERSION,
        "isolation_forest_ready": len(rows) >= 20,
        "is_anomaly": iso_anomaly or any(e["severity"] == "High" for e in events_detected),
        "anomaly_score": iso_score,
        "feature_contributions_pct": feature_contributions,
        "events": events_detected,
    }


def run_cross_condition_validation(source_type: str = "simulated") -> Dict[str, Any]:
    """
    GAP 8: Evaluates anomaly detection separation across recorded dataset windows
    without fabricating sample sizes or accuracy claims.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()

    rows = cur.execute(
        """
        SELECT surface_temp_c, activity_index, respiration_est_bpm, gait_asymmetry_pct, substr(window_end, 1, 10) AS obs_day
        FROM processed_features
        WHERE source_type = ? AND surface_temp_c IS NOT NULL AND activity_index IS NOT NULL
        ORDER BY id ASC
        """,
        (source_type,),
    ).fetchall()

    n = len(rows)
    obs_days = len({r["obs_day"] for r in rows})
    if n < 20:
        result = {
            "model_version": MODEL_VERSION,
            "dataset_scope": source_type,
            "animal_count": 1,
            "observation_days": obs_days,
            "sample_count": n,
            "status": "Insufficient labelled/historical samples for cross-validation (need >= 20 windows)",
            "precision": None,
            "recall": None,
            "f1_score": None,
            "confusion_matrix": None,
        }
        conn.close()
        return result

    X = np.array(
        [
            [
                float(r["surface_temp_c"]),
                float(r["activity_index"]),
                float(r["respiration_est_bpm"]) if r["respiration_est_bpm"] is not None else 28.0,
                float(r["gait_asymmetry_pct"]) if r["gait_asymmetry_pct"] is not None else 5.0,
            ]
            for r in rows
        ],
        dtype=float,
    )
    # Weak physiological stress ground-truth proxy for evaluation benchmarking
    y_true = np.array(
        [1 if (row[0] > 39.5 or row[2] > 50.0 or row[3] > 25.0 or row[1] < 8.0) else 0 for row in X],
        dtype=int,
    )

    split = int(n * 0.7)
    X_train, X_test = X[:split], X[split:]
    y_test = y_true[split:]

    clf = IsolationForest(n_estimators=100, contamination=0.15, random_state=42)
    clf.fit(X_train)
    y_pred = np.array([1 if p == -1 else 0 for p in clf.predict(X_test)], dtype=int)

    prec, rec, f1, _ = precision_recall_fscore_support(y_test, y_pred, average="binary", zero_division=0)
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist()

    notes = (
        f"Temporal 70/30 holdout split on {source_type} windows; "
        "evaluated against multi-sensor rule stress labels. Clinical ground-truth vet labels pending."
    )
    cur.execute(
        """
        INSERT INTO dataset_evaluations
        (model_version, dataset_scope, animal_count, observation_days, sample_count, precision_score, recall_score, f1_score, confusion_matrix_json, notes, evaluated_at)
        VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (MODEL_VERSION, source_type, obs_days, n, round(float(prec), 4), round(float(rec), 4), round(float(f1), 4), json.dumps(cm), notes, now),
    )
    conn.commit()
    conn.close()

    return {
        "model_version": MODEL_VERSION,
        "dataset_scope": source_type,
        "animal_count": 1,
        "observation_days": obs_days,
        "sample_count": n,
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1_score": round(float(f1), 4),
        "confusion_matrix": cm,
        "notes": notes,
    }