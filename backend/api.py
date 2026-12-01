import asyncio
import json
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import FRONTEND_ORIGIN, MODEL_VERSION, DEFAULT_ANIMAL_ID
from database import get_connection, init_db, utc_now

app = FastAPI(
    title="Universal Livestock Health & Behaviour AI API",
    version="2.0.0",
    description="Multi-sensor livestock monitoring backend (FastAPI + SQLite + WebSocket)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for d in dead:
            self.disconnect(d)


ws_manager = ConnectionManager()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def rows_to_dicts(rows: List[Any]) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    conn = get_connection()
    animal_count = conn.execute("SELECT COUNT(*) AS c FROM animals").fetchone()["c"]
    device_count = conn.execute("SELECT COUNT(*) AS c FROM devices").fetchone()["c"]
    conn.close()
    return {
        "status": "ok",
        "timestamp": utc_now(),
        "model_version": MODEL_VERSION,
        "animals_registered": animal_count,
        "devices_registered": device_count,
    }


@app.get("/api/animals")
def list_animals() -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM animals ORDER BY animal_id").fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.get("/api/animals/{animal_id}")
def get_animal(animal_id: str) -> Dict[str, Any]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM animals WHERE animal_id = ?", (animal_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Animal {animal_id} not found")
    devices = conn.execute(
        """
        SELECT d.*, m.limb_side FROM devices d
        JOIN device_animal_map m ON d.device_id = m.device_id
        WHERE m.animal_id = ? AND m.active = 1
        """,
        (animal_id,),
    ).fetchall()
    conn.close()
    data = dict(row)
    data["devices"] = rows_to_dicts(devices)
    return data


@app.get("/api/animals/{animal_id}/telemetry/latest")
def get_latest_telemetry(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> Dict[str, Any]:
    conn = get_connection()
    feat = conn.execute(
        """
        SELECT * FROM processed_features
        WHERE animal_id = ? AND source_type = ?
        ORDER BY window_end DESC LIMIT 1
        """,
        (animal_id, source_type),
    ).fetchone()
    raw_rows = conn.execute(
        """
        SELECT metric_name, raw_value, processed_value, unit, quality_flag, device_id, recorded_at
        FROM telemetry_raw
        WHERE animal_id = ? AND source_type = ?
        ORDER BY id DESC LIMIT 20
        """,
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    return {
        "animal_id": animal_id,
        "source_type": source_type,
        "aligned_window": dict(feat) if feat else None,
        "recent_raw": rows_to_dicts(raw_rows),
    }


@app.get("/api/animals/{animal_id}/telemetry/history")
def get_telemetry_history(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
    limit: int = Query(100, ge=1, le=2000),
) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT * FROM processed_features
        WHERE animal_id = ? AND source_type = ?
        ORDER BY window_end DESC LIMIT ?
        """,
        (animal_id, source_type, limit),
    ).fetchall()
    conn.close()
    return list(reversed(rows_to_dicts(rows)))


@app.get("/api/animals/{animal_id}/devices")
def get_animal_devices(animal_id: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT d.*, m.limb_side FROM devices d
        JOIN device_animal_map m ON d.device_id = m.device_id
        WHERE m.animal_id = ? AND m.active = 1
        """,
        (animal_id,),
    ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        sensors = conn.execute(
            "SELECT sensor_id, sensor_model, modality, unit, is_wired FROM sensors WHERE device_id = ?",
            (d["device_id"],),
        ).fetchall()
        d["sensors"] = rows_to_dicts(sensors)
        result.append(d)
    conn.close()
    return result


@app.get("/api/animals/{animal_id}/risks")
def get_animal_risks(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> Dict[str, Any]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT cr.* FROM condition_risks cr
        INNER JOIN (
            SELECT condition_name, MAX(id) AS max_id
            FROM condition_risks
            WHERE animal_id = ? AND source_type = ?
            GROUP BY condition_name
        ) latest ON cr.id = latest.max_id
        ORDER BY cr.id ASC
        """,
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    risks = rows_to_dicts(rows)
    for r in risks:
        try:
            r["evidence"] = json.loads(r.pop("evidence_json", "{}"))
        except json.JSONDecodeError:
            r["evidence"] = {}
    return {"animal_id": animal_id, "source_type": source_type, "conditions": risks}


@app.get("/api/animals/{animal_id}/alerts")
def get_animal_alerts(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
    include_resolved: bool = False,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    if include_resolved:
        rows = conn.execute(
            "SELECT * FROM explainable_alerts WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 100",
            (animal_id, source_type),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM explainable_alerts WHERE animal_id = ? AND source_type = ? AND resolved = 0 ORDER BY id DESC LIMIT 100",
            (animal_id, source_type),
        ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int) -> Dict[str, Any]:
    conn = get_connection()
    now = utc_now()
    cur = conn.execute(
        "UPDATE explainable_alerts SET acknowledged = 1, acknowledged_at = ? WHERE id = ?",
        (now, alert_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"id": alert_id, "acknowledged": True, "acknowledged_at": now}


@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int) -> Dict[str, Any]:
    conn = get_connection()
    now = utc_now()
    cur = conn.execute(
        "UPDATE explainable_alerts SET resolved = 1, resolved_at = ? WHERE id = ?",
        (now, alert_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"id": alert_id, "resolved": True, "resolved_at": now}


@app.get("/api/animals/{animal_id}/baseline")
def get_animal_baseline(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM individual_baselines WHERE animal_id = ? AND source_type = ? ORDER BY metric_name",
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.get("/api/animals/{animal_id}/behaviour-events")
def get_behaviour_events(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM behaviour_events WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 100",
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.get("/api/animals/{animal_id}/location")
def get_animal_location(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> Dict[str, Any]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT window_end AS timestamp, gps_lat AS lat, gps_lon AS lon, activity_index
        FROM processed_features
        WHERE animal_id = ? AND source_type = ? AND gps_valid = 1 AND gps_lat IS NOT NULL AND gps_lon IS NOT NULL
        ORDER BY window_end DESC LIMIT 100
        """,
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    track = list(reversed(rows_to_dicts(rows)))
    latest = track[-1] if track else None
    return {
        "animal_id": animal_id,
        "source_type": source_type,
        "has_valid_fix": latest is not None,
        "latest": latest,
        "track": track,
    }


@app.get("/api/animals/{animal_id}/feeding")
def get_animal_feeding(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM feeding_sessions WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 100",
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.get("/api/animals/{animal_id}/drinking")
def get_animal_drinking(
    animal_id: str,
    source_type: str = Query("actual", pattern="^(actual|simulated)$"),
) -> Dict[str, Any]:
    conn = get_connection()
    sensor = conn.execute("SELECT is_wired FROM sensors WHERE sensor_id = 'SEN-FARM-WATER'").fetchone()
    is_wired = bool(sensor and sensor["is_wired"] == 1)
    rows = conn.execute(
        "SELECT * FROM drinking_measurements WHERE animal_id = ? AND source_type = ? ORDER BY id DESC LIMIT 100",
        (animal_id, source_type),
    ).fetchall()
    conn.close()
    return {
        "animal_id": animal_id,
        "source_type": source_type,
        "hardware_wired": is_wired,
        "status": "Active" if is_wired else "Pending HW (Separate Load Cell + HX711 not yet wired)",
        "measurements": rows_to_dicts(rows),
    }


@app.get("/api/analytics/model-performance")
def get_model_performance() -> List[Dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM dataset_evaluations ORDER BY id DESC").fetchall()
    conn.close()
    return rows_to_dicts(rows)


@app.get("/api/analytics/dataset-summary")
def get_dataset_summary() -> Dict[str, Any]:
    conn = get_connection()
    actual_tel = conn.execute("SELECT COUNT(*) AS c FROM telemetry_raw WHERE source_type = 'actual'").fetchone()["c"]
    sim_tel = conn.execute("SELECT COUNT(*) AS c FROM telemetry_raw WHERE source_type = 'simulated'").fetchone()["c"]
    actual_win = conn.execute("SELECT COUNT(*) AS c FROM processed_features WHERE source_type = 'actual'").fetchone()["c"]
    sim_win = conn.execute("SELECT COUNT(*) AS c FROM processed_features WHERE source_type = 'simulated'").fetchone()["c"]
    days = conn.execute(
        "SELECT COUNT(DISTINCT substr(window_end, 1, 10)) AS d FROM processed_features WHERE source_type = 'actual'"
    ).fetchone()["d"]
    conn.close()
    return {
        "animals_count": 1,
        "actual_observation_days": days,
        "actual_raw_records": actual_tel,
        "simulated_raw_records": sim_tel,
        "actual_aligned_windows": actual_win,
        "simulated_aligned_windows": sim_win,
        "limitations": "Actual hardware dataset grows as live Collar/Leg/Farm nodes stream telemetry; simulated scenarios are strictly segregated.",
    }


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try:
        while True:
            await asyncio.sleep(15)
            await websocket.send_json({"type": "heartbeat", "timestamp": utc_now()})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)