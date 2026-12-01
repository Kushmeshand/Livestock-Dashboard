\# RESEARCH\_GAP\_IMPLEMENTATION.md — 8 Survey Research Gaps Implementation \& Validation



| # | Research Gap | Implementation Module | Method \& Data Structures | Validation \& Limitations |

| :--- | :--- | :--- | :--- | :--- |

| \*\*1\*\* | \*\*Individual Animal Baseline\*\* | `backend/baseline\_engine.py` | Per-animal rolling Median, IQR, Mean, Std over 120 windows; outlier-protected updates (`is\_anomalous\_window` guard); explicit `Insufficient Data` (<15 samples) \& learning progress %. | Prevents single-herd fixed thresholds; requires multi-day observation per animal for circadian refinement. |

| \*\*2\*\* | \*\*Multimodal Sensor Fusion\*\* | `backend/feature\_processor.py` | Time-window alignment (`30s`) across Collar, Left/Right Leg bands, Farm DHT22, RFID Feeder, and Drinking HX711; tracks `contributing\_modalities` and `missing\_modalities`. | Fuses normalized features without averaging raw disparate units; confidence scales dynamically with active sensor count. |

| \*\*3\*\* | \*\*Filtering \& Feature Extraction\*\* | `backend/feature\_processor.py` | Physical range gating (`VALID\_RANGES`), MAD outlier rejection, smoothed window means, bilateral gait asymmetry %, and THI computation; raw vs. processed values stored separately. | DS18B20 represents surface/contact temperature only; FSR402 represents respiration-related chest/neck pressure cycles. |

| \*\*4\*\* | \*\*Explainable Health-Risk Alerts\*\* | `backend/explainable\_alerts.py` | Structured alerts with category, severity, sensor evidence, baseline deviation, contributing features, confidence %, farmer action, deduplication (`dedup\_key`), and acknowledge/resolve lifecycle. | Uses deterministic evidence + normalized feature z-contributions; never fabricates unsupported clinical diagnoses. |

| \*\*5\*\* | \*\*Sensor Fault \& Missing Data\*\* | `backend/blynk\_collector.py` \& `feature\_processor.py` | Hardware heartbeat polling (`isHardwareConnected`), stale-data detection (`>30s`), `quality\_flag` (`valid`/`stale`/`noisy`/`missing`/`pending\_hw`), graceful degradation. | Disconnected nodes never halt the pipeline or silently masquerade as live values. |

| \*\*6\*\* | \*\*Adaptive Monitoring\*\* | `backend/adaptive\_monitor.py` | Dynamic policy states (`Normal` 10s, `Elevated` 5s, `Event-Triggered` 2s) logged in `adaptive\_monitoring\_logs`. | Backend updates target cadence and virtual config; physical MCU sleep/interval changes require online ESP32 sync. |

| \*\*7\*\* | \*\*Behaviour \& Welfare Detection\*\* | `backend/ml\_risk\_engine.py` | Multivariate Isolation Forest (`n\_estimators=100`) + interpretable kinematic rules for inactivity, restlessness, gait asymmetry, and sudden motion spikes stored in `behaviour\_events`. | Sudden motion spikes are labelled conservatively as motion spikes rather than unvalidated falls or aggression. |

| \*\*8\*\* | \*\*Dataset \& Cross-Condition Validation\*\* | `backend/ml\_risk\_engine.py` (`run\_cross\_condition\_validation`) | Temporal 70/30 holdout evaluation reporting Precision, Recall, F1-score, and Confusion Matrix in `dataset\_evaluations` with strict `actual` vs. `simulated` isolation. | Metrics are computed solely from recorded windows; clinical veterinary ground-truth labels remain pending field trials. |

