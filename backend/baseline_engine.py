import math
from typing import Any, Dict, List, Optional
import numpy as np

from config import MIN_BASELINE_SAMPLES
from database import get_connection, utc_now

BASELINE_METRICS = [
    "surface_temp_c",
    "activity_index",
    "respiration_est_bpm",
    "left_step_activity",
    "right_step_activity",
    "gait_asymmetry_pct",
]


def compute_robust_stats(values: List[float]) -> Dict[str, float]:
    arr = np.array(values, dtype=float)
    q25, med, q75 = np.percentile(arr, [25, 50, 75])
    iqr = float(max(q75 - q25, 1e-4))
    mean_v = float(np.mean(arr))
    std_v = float(max(np.std(arr), 1e-4))
    return {
        "median": round(float(med), 4),
        "iqr": round(iqr, 4),
        "mean": round(mean_v, 4),
        "std": round(std_v, 4),
    }


def update_and_evaluate_baselines(
    animal_id: str,
    current_features: Dict[str, Any],
    source_type: str = "actual",
    is_anomalous_window: bool = False,
) -> Dict[str, Any]:
    """
    GAP 1: Maintains individual per-animal rolling baselines.
    Prevents anomalous periods from immediately corrupting normal reference ranges.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()
    results: Dict[str, Any] = {}

    for metric in BASELINE_METRICS:
        cur_val = current_features.get(metric)
        rows = cur.execute(
            f"""
            SELECT {metric} AS val FROM processed_features
            WHERE animal_id = ? AND source_type = ? AND {metric} IS NOT NULL
            ORDER BY id DESC LIMIT 120
            """,
            (animal_id, source_type),
        ).fetchall()
        hist_vals = [float(r["val"]) for r in rows if r["val"] is not None]

        # Include current reading in historical pool only if window is not flagged anomalous
        if cur_val is not None and not is_anomalous_window:
            hist_vals.insert(0, float(cur_val))

        sample_count = len(hist_vals)
        progress_pct = round(min(100.0, (sample_count / float(MIN_BASELINE_SAMPLES)) * 100.0), 1)

        if sample_count < MIN_BASELINE_SAMPLES:
            status = "Insufficient Data"
            stats = compute_robust_stats(hist_vals) if sample_count > 0 else {"median": None, "iqr": None, "mean": None, "std": None}
            z_robust = 0.0
            dev_pct = 0.0
        else:
            status = "Ready"
            stats = compute_robust_stats(hist_vals)
            if cur_val is not None and stats["median"] is not None:
                z_robust = round((float(cur_val) - stats["median"]) / (stats["iqr"] * 0.7413), 2)
                base_ref = stats["median"] if abs(stats["median"]) > 1e-3 else 1.0
                dev_pct = round(((float(cur_val) - stats["median"]) / abs(base_ref)) * 100.0, 1)
            else:
                z_robust = 0.0
                dev_pct = 0.0

        cur.execute(
            """
            INSERT INTO individual_baselines
            (animal_id, metric_name, median_val, iqr_val, mean_val, std_val, sample_count, learning_progress_pct, status, updated_at, source_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(animal_id, metric_name, source_type) DO UPDATE SET
                median_val = excluded.median_val,
                iqr_val = excluded.iqr_val,
                mean_val = excluded.mean_val,
                std_val = excluded.std_val,
                sample_count = excluded.sample_count,
                learning_progress_pct = excluded.learning_progress_pct,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (
                animal_id,
                metric,
                stats["median"],
                stats["iqr"],
                stats["mean"],
                stats["std"],
                sample_count,
                progress_pct,
                status,
                now,
                source_type,
            ),
        )

        results[metric] = {
            "status": status,
            "current": cur_val,
            "median": stats["median"],
            "iqr": stats["iqr"],
            "mean": stats["mean"],
            "std": stats["std"],
            "z_robust": z_robust,
            "deviation_pct": dev_pct,
            "sample_count": sample_count,
            "learning_progress_pct": progress_pct,
            "updated_at": now,
        }

    conn.commit()
    conn.close()
    return results