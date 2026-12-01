import json
from typing import Any, Dict, List
from database import get_connection, utc_now


def generate_explainable_alerts(
    animal_id: str,
    risk_summary: Dict[str, Any],
    baselines: Dict[str, Any],
    ml_result: Dict[str, Any],
    source_type: str = "actual",
) -> List[Dict[str, Any]]:
    """
    GAP 4: Generates structured, evidence-backed alerts with baseline comparisons,
    contributing features, confidence, and recommended farmer actions.
    Deduplicates unresolved alerts for the same category.
    """
    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()
    created_alerts: List[Dict[str, Any]] = []

    for cond in risk_summary.get("conditions", []):
        sev = cond["risk_level"]
        if sev not in ("Moderate", "High"):
            continue

        cat = cond["condition_name"]
        dedup_key = f"{animal_id}:{source_type}:{cat}:{sev}"

        existing = cur.execute(
            """
            SELECT id FROM explainable_alerts
            WHERE dedup_key = ? AND resolved = 0
            ORDER BY id DESC LIMIT 1
            """,
            (dedup_key,),
        ).fetchone()
        if existing:
            continue

        evidence_str = ", ".join(f"{k}={v}" for k, v in cond.get("evidence", {}).items() if v is not None)
        base_notes = []
        for feat in cond.get("contributing_features", []):
            b = baselines.get(feat)
            if b and b.get("status") == "Ready":
                base_notes.append(f"{feat}: current={b['current']} vs median={b['median']} ({b['deviation_pct']}%)")
        baseline_comp = "; ".join(base_notes) if base_notes else "Baseline still accumulating (<15 windows); rule thresholds applied."

        contrib_str = json.dumps({
            "condition_features": cond.get("contributing_features", []),
            "ml_feature_attribution_pct": ml_result.get("feature_contributions_pct", {}),
        })
        title = f"{sev} {cat} — Animal {animal_id}"

        cur.execute(
            """
            INSERT INTO explainable_alerts
            (animal_id, dedup_key, category, severity, title, evidence_summary, baseline_comparison,
             contributing_features, recommended_action, confidence, source_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                animal_id,
                dedup_key,
                cat,
                sev,
                title,
                evidence_str or "Multi-sensor threshold exceeded",
                baseline_comp,
                contrib_str,
                cond.get("action", "Inspect animal and verify sensor readings."),
                cond.get("confidence", 50.0),
                source_type,
                now,
            ),
        )
        created_alerts.append({
            "id": cur.lastrowid,
            "animal_id": animal_id,
            "category": cat,
            "severity": sev,
            "title": title,
            "evidence_summary": evidence_str,
            "baseline_comparison": baseline_comp,
            "recommended_action": cond.get("action"),
            "confidence": cond.get("confidence", 50.0),
            "created_at": now,
        })

    conn.commit()
    conn.close()
    return created_alerts