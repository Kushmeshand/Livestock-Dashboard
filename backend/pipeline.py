from typing import Any, Dict
from adaptive_monitor import evaluate_adaptive_mode
from baseline_engine import update_and_evaluate_baselines
from blynk_collector import poll_all_devices, push_blynk_summary
from condition_risk_engine import evaluate_all_conditions
from config import DEFAULT_ANIMAL_ID
from explainable_alerts import generate_explainable_alerts
from feature_processor import align_and_extract_window
from ml_risk_engine import detect_behaviour_and_anomaly


def run_analysis_cycle(
    animal_id: str = DEFAULT_ANIMAL_ID,
    source_type: str = "actual",
    poll_blynk: bool = True,
) -> Dict[str, Any]:
    """
    Runs one complete end-to-end window alignment, baseline update, anomaly detection,
    8-condition risk scoring, adaptive monitoring, and explainable alert generation cycle.
    """
    poll_res = poll_all_devices(animal_id) if (poll_blynk and source_type == "actual") else None
    features = align_and_extract_window(animal_id=animal_id, source_type=source_type)

    # First pass baseline evaluation to detect anomaly before updating normal reference pool
    prelim_baselines = update_and_evaluate_baselines(
        animal_id=animal_id,
        current_features=features,
        source_type=source_type,
        is_anomalous_window=True,
    )
    ml_res = detect_behaviour_and_anomaly(
        animal_id=animal_id,
        features=features,
        baselines=prelim_baselines,
        source_type=source_type,
    )
    baselines = update_and_evaluate_baselines(
        animal_id=animal_id,
        current_features=features,
        source_type=source_type,
        is_anomalous_window=ml_res["is_anomaly"],
    )
    risks = evaluate_all_conditions(
        animal_id=animal_id,
        features=features,
        baselines=baselines,
        ml_result=ml_res,
        source_type=source_type,
    )
    alerts = generate_explainable_alerts(
        animal_id=animal_id,
        risk_summary=risks,
        baselines=baselines,
        ml_result=ml_res,
        source_type=source_type,
    )
    adaptive = evaluate_adaptive_mode(
        animal_id=animal_id,
        overall_risk_level=risks["overall_level"],
        has_sudden_event=ml_res["is_anomaly"],
        source_type=source_type,
    )

    # Push compact summary back to Collar Blynk datastreams V10-V17 when running actual cycle
    if poll_blynk and source_type == "actual":
        cond_map = {c["condition_name"]: c["risk_level"] for c in risks["conditions"]}
        b_stat = next((v["status"] for v in baselines.values() if v["status"] == "Ready"), "Learning")
        top_alert = alerts[0]["evidence_summary"][:180] if alerts else "All monitored parameters within expected range."
        push_blynk_summary({
            "V10": b_stat,
            "V11": adaptive["current_mode"],
            "V12": f"Overall: {risks['overall_level']}",
            "V13": top_alert,
            "V14": int(round(risks["overall_score"])),
            "V15": risks["overall_level"],
            "V16": f"Lame:{cond_map.get('Lameness Risk','--')}|Heat:{cond_map.get('Heat Stress Risk','--')}|Resp:{cond_map.get('Respiratory Risk','--')}|Temp:{cond_map.get('Temperature Risk','--')}",
            "V17": f"Feed:{cond_map.get('Appetite Change Risk','--')}|Water:{cond_map.get('Water Intake Risk','--')}|Rest:{cond_map.get('Abnormal Resting Risk','--')}|Isol:{cond_map.get('Isolation Behaviour Risk','--')}",
        })

    return {
        "animal_id": animal_id,
        "source_type": source_type,
        "poll": poll_res,
        "features": features,
        "baselines": baselines,
        "ml": ml_res,
        "risks": risks,
        "alerts_created": alerts,
        "adaptive": adaptive,
    }