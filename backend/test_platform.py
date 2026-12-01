from fastapi.testclient import TestClient
from api import app
from database import init_db
from simulator import run_all_12_scenarios
from ml_risk_engine import run_cross_condition_validation

client = TestClient(app)


def test_health_and_animals():
    init_db()
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    animals = client.get("/api/animals").json()
    assert len(animals) >= 1
    assert animals[0]["animal_id"] == "A01"


def test_all_12_simulated_scenarios_isolated():
    results = run_all_12_scenarios("A01")
    assert len(results) == 12
    for item in results:
        assert item["overall_level"] in ("Low", "Moderate", "High", "Insufficient Data")

    # Verify simulated data never contaminates actual telemetry
    actual_latest = client.get("/api/animals/A01/telemetry/latest?source_type=actual").json()
    sim_latest = client.get("/api/animals/A01/telemetry/latest?source_type=simulated").json()
    assert actual_latest["source_type"] == "actual"
    assert sim_latest["source_type"] == "simulated"
    assert sim_latest["aligned_window"] is not None


def test_gps_missing_fix_honesty_and_validation_run():
    loc = client.get("/api/animals/A01/location?source_type=actual").json()
    assert "has_valid_fix" in loc

    eval_res = run_cross_condition_validation(source_type="simulated")
    assert eval_res["sample_count"] >= 12