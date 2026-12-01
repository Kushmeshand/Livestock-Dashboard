\# API\_DOCUMENTATION.md — FastAPI REST \& WebSocket Contract (v2.0)



Base URL (Local): `http://localhost:8000`

Interactive Swagger Docs: `http://localhost:8000/docs`



\## Security \& Isolation Rules

\- \*\*Zero Frontend Secrets:\*\* Blynk authentication tokens exist strictly in backend `.env` and are never returned by any endpoint or stored in React.

\- \*\*Actual vs. Simulated Separation:\*\* All animal telemetry, risk, alert, baseline, location, feeding, and drinking endpoints accept `?source\_type=actual` (default) or `?source\_type=simulated`.



\## REST Endpoints



| Method | Endpoint | Purpose |

| :--- | :--- | :--- |

| `GET` | `/api/health` | Service health check, UTC timestamp, model version, registered counts |

| `GET` | `/api/animals` | List all registered animals |

| `GET` | `/api/animals/{animal\_id}` | Animal profile + active assigned hardware devices |

| `GET` | `/api/animals/{animal\_id}/telemetry/latest` | Latest window-aligned multimodal feature vector + recent raw readings |

| `GET` | `/api/animals/{animal\_id}/telemetry/history` | Time-series historical aligned feature windows (`?limit=100`) |

| `GET` | `/api/animals/{animal\_id}/devices` | Device connectivity (`online` / `offline` / `stale`), `last\_seen\_at`, mode, and sensor wiring status |

| `GET` | `/api/animals/{animal\_id}/risks` | Latest evaluation across all 8 health \& welfare risk categories |

| `GET` | `/api/animals/{animal\_id}/alerts` | Explainable health alerts with evidence, baseline comparison, and actions |

| `POST` | `/api/alerts/{alert\_id}/acknowledge` | Mark an alert as acknowledged with UTC timestamp |

| `POST` | `/api/alerts/{alert\_id}/resolve` | Mark an alert as resolved with UTC timestamp |

| `GET` | `/api/animals/{animal\_id}/baseline` | Individual rolling IQR/mean/std baseline \& learning progress % |

| `GET` | `/api/animals/{animal\_id}/behaviour-events` | Detected behaviour/welfare events, duration, severity, recovery status |

| `GET` | `/api/animals/{animal\_id}/location` | Validated NEO-6M GPS fix \& movement track (`has\_valid\_fix=false` if no fix) |

| `GET` | `/api/animals/{animal\_id}/feeding` | MFRC522 RFID + Hopper HX711 feeding session history |

| `GET` | `/api/animals/{animal\_id}/drinking` | Drinking station HX711 status (`Pending HW` until wired) \& measurements |

| `GET` | `/api/analytics/model-performance` | Cross-condition model evaluation metrics (Precision, Recall, F1, Confusion Matrix) |

| `GET` | `/api/analytics/dataset-summary` | Honest actual vs. simulated sample counts, observation days, and limitations |



\## WebSocket Endpoint

\- \*\*`WS /ws/live`\*\*: Streams JSON events (`telemetry\_update`, `risk\_update`, `alert\_created`, `device\_status`, `heartbeat`) to connected React clients in real time.

