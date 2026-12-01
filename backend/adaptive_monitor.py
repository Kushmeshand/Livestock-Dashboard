from typing import Any, Dict
from database import get_connection, utc_now


def evaluate_adaptive_mode(
    animal_id: str,
    overall_risk_level: str,
    has_sudden_event: bool,
    source_type: str = "actual",
) -> Dict[str, Any]:
    """
    GAP 6: Adaptive Monitoring Policy Engine.
    - Normal mode: 10s backend polling / standard cadence
    - Elevated mode: 5s cadence when Moderate risk persists
    - Event-Triggered mode: 2s rapid cadence during High risk or sudden behaviour events
    Logs every mode transition in SQLite and updates device configuration records.
    """
    if has_sudden_event or overall_risk_level == "High":
        target_mode = "Event-Triggered"
        target_interval = 2
        reason = "High risk or sudden behavioural event detected"
    elif overall_risk_level == "Moderate":
        target_mode = "Elevated"
        target_interval = 5
        reason = "Moderate condition risk requires closer observation"
    else:
        target_mode = "Normal"
        target_interval = 10
        reason = "Parameters within expected baseline range"

    conn = get_connection()
    cur = conn.cursor()
    now = utc_now()

    dev_row = cur.execute(
        "SELECT monitoring_mode, sampling_interval_s FROM devices WHERE device_id = 'COL-A01-ESP32'"
    ).fetchone()
    prev_mode = dev_row["monitoring_mode"] if dev_row else "Normal"

    if prev_mode != target_mode:
        cur.execute(
            """
            UPDATE devices SET monitoring_mode = ?, sampling_interval_s = ?
            WHERE device_id IN ('COL-A01-ESP32', 'LEG-A01-L', 'LEG-A01-R')
            """,
            (target_mode, target_interval),
        )
        cur.execute(
            """
            INSERT INTO adaptive_monitoring_logs
            (animal_id, device_id, previous_mode, new_mode, new_interval_s, trigger_reason, source_type, changed_at)
            VALUES (?, 'COL-A01-ESP32', ?, ?, ?, ?, ?, ?)
            """,
            (animal_id, prev_mode, target_mode, target_interval, reason, source_type, now),
        )

    conn.commit()
    conn.close()

    return {
        "previous_mode": prev_mode,
        "current_mode": target_mode,
        "sampling_interval_s": target_interval,
        "trigger_reason": reason,
        "firmware_sync_note": "Backend policy updated; ESP32/ESP8266 adopt interval via V0/config sync when online.",
    }