import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from config import SQLITE_DB_PATH, DEVICE_REGISTRY, DEFAULT_ANIMAL_ID


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_connection(db_path: str = SQLITE_DB_PATH) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: str = SQLITE_DB_PATH) -> None:
    conn = get_connection(db_path)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS animals (
            animal_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            breed TEXT NOT NULL,
            age_years REAL,
            notes TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            device_name TEXT NOT NULL,
            device_type TEXT NOT NULL,
            mcu_type TEXT NOT NULL,
            template_id TEXT,
            status TEXT NOT NULL DEFAULT 'offline',
            last_seen_at TEXT,
            sampling_interval_s INTEGER NOT NULL DEFAULT 5,
            monitoring_mode TEXT NOT NULL DEFAULT 'Normal'
        );

        CREATE TABLE IF NOT EXISTS device_animal_map (
            map_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL REFERENCES devices(device_id),
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            limb_side TEXT,
            assigned_at TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS sensors (
            sensor_id TEXT PRIMARY KEY,
            device_id TEXT NOT NULL REFERENCES devices(device_id),
            sensor_model TEXT NOT NULL,
            modality TEXT NOT NULL,
            unit TEXT NOT NULL,
            calibration_offset REAL NOT NULL DEFAULT 0.0,
            calibration_scale REAL NOT NULL DEFAULT 1.0,
            is_wired INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS telemetry_raw (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            device_id TEXT NOT NULL REFERENCES devices(device_id),
            sensor_id TEXT NOT NULL,
            metric_name TEXT NOT NULL,
            raw_value REAL,
            processed_value REAL,
            unit TEXT,
            quality_flag TEXT NOT NULL DEFAULT 'valid',
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            recorded_at TEXT NOT NULL,
            ingested_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_tel_animal_time ON telemetry_raw(animal_id, source_type, recorded_at);

        CREATE TABLE IF NOT EXISTS processed_features (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            window_start TEXT NOT NULL,
            window_end TEXT NOT NULL,
            surface_temp_c REAL,
            activity_index REAL,
            accel_mag REAL,
            accel_var REAL,
            gyro_mag REAL,
            respiration_est_bpm REAL,
            cough_count INTEGER,
            left_step_activity REAL,
            right_step_activity REAL,
            gait_asymmetry_pct REAL,
            gps_lat REAL,
            gps_lon REAL,
            gps_valid INTEGER NOT NULL DEFAULT 0,
            ambient_temp_c REAL,
            ambient_humidity_pct REAL,
            thi REAL,
            contributing_modalities TEXT NOT NULL,
            missing_modalities TEXT NOT NULL,
            data_confidence REAL NOT NULL,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated'))
        );
        CREATE INDEX IF NOT EXISTS idx_feat_animal_time ON processed_features(animal_id, source_type, window_end);

        CREATE TABLE IF NOT EXISTS individual_baselines (
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            metric_name TEXT NOT NULL,
            median_val REAL,
            iqr_val REAL,
            mean_val REAL,
            std_val REAL,
            sample_count INTEGER NOT NULL DEFAULT 0,
            learning_progress_pct REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'Insufficient Data',
            updated_at TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            PRIMARY KEY (animal_id, metric_name, source_type)
        );

        CREATE TABLE IF NOT EXISTS condition_risks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            condition_name TEXT NOT NULL,
            risk_level TEXT NOT NULL CHECK(risk_level IN ('Low', 'Moderate', 'High', 'Insufficient Data', 'Pending')),
            risk_score REAL,
            confidence REAL NOT NULL,
            evidence_json TEXT NOT NULL,
            contributing_features TEXT NOT NULL,
            model_version TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            evaluated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_risk_animal_time ON condition_risks(animal_id, source_type, evaluated_at);

        CREATE TABLE IF NOT EXISTS explainable_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            dedup_key TEXT NOT NULL,
            category TEXT NOT NULL,
            severity TEXT NOT NULL,
            title TEXT NOT NULL,
            evidence_summary TEXT NOT NULL,
            baseline_comparison TEXT NOT NULL,
            contributing_features TEXT NOT NULL,
            recommended_action TEXT NOT NULL,
            confidence REAL NOT NULL,
            acknowledged INTEGER NOT NULL DEFAULT 0,
            acknowledged_at TEXT,
            resolved INTEGER NOT NULL DEFAULT 0,
            resolved_at TEXT,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_alerts_animal ON explainable_alerts(animal_id, source_type, resolved, created_at);

        CREATE TABLE IF NOT EXISTS behaviour_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            anomaly_score REAL,
            duration_seconds INTEGER NOT NULL DEFAULT 0,
            evidence_json TEXT NOT NULL,
            recovery_status TEXT NOT NULL DEFAULT 'Monitoring',
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            started_at TEXT NOT NULL,
            ended_at TEXT
        );

        CREATE TABLE IF NOT EXISTS feeding_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            device_id TEXT NOT NULL,
            rfid_uid TEXT,
            hopper_start_g REAL,
            hopper_end_g REAL,
            feed_consumed_g REAL,
            attribution_confidence REAL NOT NULL DEFAULT 0.0,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            started_at TEXT NOT NULL,
            ended_at TEXT
        );

        CREATE TABLE IF NOT EXISTS drinking_measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL REFERENCES animals(animal_id),
            device_id TEXT NOT NULL,
            container_weight_g REAL,
            water_consumed_g REAL,
            status TEXT NOT NULL DEFAULT 'Pending HW',
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            recorded_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS environmental_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            ambient_temp_c REAL,
            humidity_pct REAL,
            thi REAL,
            quality_flag TEXT NOT NULL DEFAULT 'valid',
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            recorded_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS adaptive_monitoring_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            previous_mode TEXT NOT NULL,
            new_mode TEXT NOT NULL,
            new_interval_s INTEGER NOT NULL,
            trigger_reason TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK(source_type IN ('actual', 'simulated')),
            changed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS model_versions (
            model_version TEXT PRIMARY KEY,
            algorithm TEXT NOT NULL,
            feature_list_json TEXT NOT NULL,
            limitations TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dataset_evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_version TEXT NOT NULL,
            dataset_scope TEXT NOT NULL,
            animal_count INTEGER NOT NULL,
            observation_days INTEGER NOT NULL,
            sample_count INTEGER NOT NULL,
            precision_score REAL,
            recall_score REAL,
            f1_score REAL,
            confusion_matrix_json TEXT,
            notes TEXT NOT NULL,
            evaluated_at TEXT NOT NULL
        );
        """
    )

    now = utc_now()
    cur.execute(
        """
        INSERT OR IGNORE INTO animals (animal_id, name, breed, age_years, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            DEFAULT_ANIMAL_ID,
            "Gauri (A01)",
            "Sahiwal Cross",
            3.5,
            "Primary multi-sensor wearable + barn station subject",
            now,
        ),
    )

    for dev_id, info in DEVICE_REGISTRY.items():
        cur.execute(
            """
            INSERT OR IGNORE INTO devices (device_id, device_name, device_type, mcu_type, template_id, status)
            VALUES (?, ?, ?, ?, ?, 'offline')
            """,
            (dev_id, info["device_name"], info["device_type"], info["mcu_type"], info["template_id"]),
        )
        cur.execute(
            """
            INSERT OR IGNORE INTO device_animal_map (map_id, device_id, animal_id, limb_side, assigned_at, active)
            VALUES (
                (SELECT map_id FROM device_animal_map WHERE device_id = ? AND animal_id = ? AND active = 1),
                ?, ?, ?, ?, 1
            )
            """,
            (dev_id, DEFAULT_ANIMAL_ID, dev_id, DEFAULT_ANIMAL_ID, info["limb_side"], now),
        )

    sensors_seed = [
        ("SEN-COL-MPU", "COL-A01-ESP32", "MPU6050", "motion", "index", 1),
        ("SEN-COL-TMP", "COL-A01-ESP32", "DS18B20", "surface_temperature", "C", 1),
        ("SEN-COL-FSR", "COL-A01-ESP32", "FSR402", "respiration_indicator", "bpm", 1),
        ("SEN-COL-MIC", "COL-A01-ESP32", "INMP441", "acoustic_cough", "count", 1),
        ("SEN-COL-GPS", "COL-A01-ESP32", "NEO-6M", "location", "deg", 1),
        ("SEN-LEGL-MPU", "LEG-A01-L", "MPU6050", "left_gait", "index", 1),
        ("SEN-LEGR-MPU", "LEG-A01-R", "MPU6050", "right_gait", "index", 1),
        ("SEN-FARM-DHT", "FARM-UNIT-01", "DHT22", "environment", "C/%", 1),
        ("SEN-FARM-RFID", "FARM-UNIT-01", "MFRC522", "identification", "uid", 1),
        ("SEN-FARM-FEED", "FARM-UNIT-01", "HX711+LoadCell", "feed_weight", "g", 1),
        ("SEN-FARM-WATER", "FARM-UNIT-01", "HX711+LoadCell", "water_weight", "g", 0),
    ]
    for s in sensors_seed:
        cur.execute(
            """
            INSERT OR IGNORE INTO sensors (sensor_id, device_id, sensor_model, modality, unit, is_wired)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            s,
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"[DB] Initialized normalized SQLite database at {SQLITE_DB_PATH}")