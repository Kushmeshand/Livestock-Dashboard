import os
from dotenv import load_dotenv

load_dotenv()

BLYNK_SERVER = os.getenv("BLYNK_SERVER", "https://blynk.cloud").rstrip("/")
BLYNK_COLLAR_TOKEN = os.getenv("BLYNK_COLLAR_TOKEN", "")
BLYNK_LEG_LEFT_TOKEN = os.getenv("BLYNK_LEG_LEFT_TOKEN", "")
BLYNK_LEG_RIGHT_TOKEN = os.getenv("BLYNK_LEG_RIGHT_TOKEN", "")
BLYNK_FARM_TOKEN = os.getenv("BLYNK_FARM_TOKEN", "")

POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "5"))
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "data/livestock_health.db")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

STALE_THRESHOLD_SECONDS = 30
ALIGNMENT_WINDOW_SECONDS = 30
MIN_BASELINE_SAMPLES = 15
MODEL_VERSION = "hybrid-v2.0-iforest-rule"

DEFAULT_ANIMAL_ID = "A01"

DEVICE_REGISTRY = {
    "COL-A01-ESP32": {
        "device_name": "Animal_A01_Collar",
        "device_type": "collar",
        "mcu_type": "ESP32 DevKit V1",
        "template_id": "TMPL350aBT-ZS",
        "token_env": "BLYNK_COLLAR_TOKEN",
        "limb_side": None,
    },
    "LEG-A01-L": {
        "device_name": "Animal_A01_LegLeft",
        "device_type": "leg_band",
        "mcu_type": "NodeMCU ESP8266",
        "template_id": "TMPL3_es2XzuB",
        "token_env": "BLYNK_LEG_LEFT_TOKEN",
        "limb_side": "left",
    },
    "LEG-A01-R": {
        "device_name": "Animal_A01_LegRight",
        "device_type": "leg_band",
        "mcu_type": "NodeMCU ESP8266",
        "template_id": "TMPL3_es2XzuB",
        "token_env": "BLYNK_LEG_RIGHT_TOKEN",
        "limb_side": "right",
    },
    "FARM-UNIT-01": {
        "device_name": "Farm_Unit_01",
        "device_type": "farm_station",
        "mcu_type": "ESP32 DevKit V1",
        "template_id": "TMPL3AVqyP4JI",
        "token_env": "BLYNK_FARM_TOKEN",
        "limb_side": None,
    },
}