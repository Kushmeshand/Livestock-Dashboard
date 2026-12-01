import { useEffect, useState, useCallback } from "react";
import {
  Activity, AlertTriangle, BarChart3, BookOpen, CheckCircle2, Cpu,
  Droplets, FileText, HeartPulse, LayoutDashboard, MapPin, Radio,
  RefreshCw, Settings, ShieldAlert, Utensils, Wifi, WifiOff
} from "lucide-react";
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend
} from "recharts";
import { LivestockAPI, WS_URL } from "./api";
import GpsMap from "./GpsMap";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "animals", label: "Animals", icon: HeartPulse },
  { id: "analytics", label: "Health Analytics", icon: BarChart3 },
  { id: "feeding", label: "Feeding Station", icon: Utensils },
  { id: "drinking", label: "Drinking Station", icon: Droplets },
  { id: "behaviour", label: "Behaviour Monitoring", icon: Activity },
  { id: "gps", label: "GPS & Location", icon: MapPin },
  { id: "alerts", label: "Alerts", icon: AlertTriangle },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "research", label: "Research Intelligence", icon: BookOpen },
  { id: "devices", label: "Device Management", icon: Cpu },
  { id: "settings", label: "Settings", icon: Settings },
];

const RESEARCH_GAPS = [
  { id: 1, title: "Individual Animal Baseline", status: "Implemented", algo: "Rolling Median / IQR + Outlier Guard (baseline_engine.py)", limit: "Requires >=15 windows per animal; multi-day circadian profile refines over time." },
  { id: 2, title: "Multimodal Sensor Fusion", status: "Implemented", algo: "30s Window Alignment + Modality Contribution Tracking (feature_processor.py)", limit: "Confidence scales dynamically when optional/unwired modalities are missing." },
  { id: 3, title: "Filtering & Feature Extraction", status: "Implemented", algo: "Physical Range Gating + MAD Outlier Rejection + THI & Gait Asymmetry", limit: "DS18B20 is surface contact temp; FSR402 is respiration-related indicator." },
  { id: 4, title: "Explainable Health-Risk Alerts", status: "Implemented", algo: "Evidence + Baseline Delta + Feature Attribution + Dedup (explainable_alerts.py)", limit: "Risk indices (0-100) represent anomaly severity, not clinical diagnosis." },
  { id: 5, title: "Sensor Fault & Missing Data", status: "Implemented", algo: "Heartbeat Polling + >30s Stale Flagging + Graceful Degradation (blynk_collector.py)", limit: "Offline/stale nodes never masquerade as live values." },
  { id: 6, title: "Adaptive Monitoring", status: "Implemented", algo: "Normal (10s) / Elevated (5s) / Event-Triggered (2s) Policy Engine", limit: "Physical MCU interval shifts require online ESP32 sync." },
  { id: 7, title: "Behaviour & Welfare Detection", status: "Implemented", algo: "Isolation Forest + Kinematic Rules (ml_risk_engine.py)", limit: "Sudden spikes labelled conservatively without unverified fall/aggression claims." },
  { id: 8, title: "Dataset & Cross-Condition Validation", status: "Partial (Awaiting Field Data)", algo: "Temporal 70/30 Holdout Precision/Recall/F1 + Confusion Matrix", limit: "Clinical ground-truth vet labels pending live multi-day farm trials." },
];

function badgeStyle(level) {
  if (!level) return "bg-slate-800 text-slate-300 border-slate-700";
  const l = level.toLowerCase();
  if (l.includes("high") || l.includes("crit") || l.includes("offline")) return "bg-red-950/70 text-red-300 border-red-700/60";
  if (l.includes("mod") || l.includes("stale") || l.includes("elevated")) return "bg-amber-950/70 text-amber-300 border-amber-700/60";
  if (l.includes("low") || l.includes("online") || l.includes("ready") || l.includes("normal")) return "bg-emerald-950/80 text-emerald-300 border-emerald-700/60";
  return "bg-teal-950/70 text-teal-300 border-teal-700/60";
}

export default function App() {
  const [activeTab, setActiveTab] = useState("dashboard");
  const [animals, setAnimals] = useState([]);
  const [animalId, setAnimalId] = useState("A01");
  const [sourceType, setSourceType] = useState("actual");
  const [wsConnected, setWsConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [animalDetail, setAnimalDetail] = useState(null);
  const [latest, setLatest] = useState(null);
  const [history, setHistory] = useState([]);
  const [devices, setDevices] = useState([]);
  const [risks, setRisks] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [baselines, setBaselines] = useState([]);
  const [events, setEvents] = useState([]);
  const [locationData, setLocationData] = useState(null);
  const [feeding, setFeeding] = useState([]);
  const [drinking, setDrinking] = useState(null);
  const [datasetSummary, setDatasetSummary] = useState(null);
  const [modelPerf, setModelPerf] = useState([]);

  const loadAll = useCallback(async () => {
    try {
      setError("");
      const [
        animList, detail, latRes, histRes, devRes, riskRes, alertRes,
        baseRes, evRes, locRes, feedRes, drinkRes, dsRes, perfRes
      ] = await Promise.all([
        LivestockAPI.getAnimals(),
        LivestockAPI.getAnimal(animalId),
        LivestockAPI.getLatestTelemetry(animalId, sourceType),
        LivestockAPI.getHistory(animalId, sourceType, 50),
        LivestockAPI.getDevices(animalId),
        LivestockAPI.getRisks(animalId, sourceType),
        LivestockAPI.getAlerts(animalId, sourceType, true),
        LivestockAPI.getBaseline(animalId, sourceType),
        LivestockAPI.getBehaviourEvents(animalId, sourceType),
        LivestockAPI.getLocation(animalId, sourceType),
        LivestockAPI.getFeeding(animalId, sourceType),
        LivestockAPI.getDrinking(animalId, sourceType),
        LivestockAPI.getDatasetSummary(),
        LivestockAPI.getModelPerformance(),
      ]);
      setAnimals(animList);
      setAnimalDetail(detail);
      setLatest(latRes);
      setHistory(histRes);
      setDevices(devRes);
      setRisks(riskRes.conditions || []);
      setAlerts(alertRes);
      setBaselines(baseRes);
      setEvents(evRes);
      setLocationData(locRes);
      setFeeding(feedRes);
      setDrinking(drinkRes);
      setDatasetSummary(dsRes);
      setModelPerf(perfRes);
    } catch (e) {
      setError(`Backend unreachable (${e.message}). Start FastAPI server on port 8000.`);
    } finally {
      setLoading(false);
    }
  }, [animalId, sourceType]);

  useEffect(() => {
    loadAll();
    const timer = setInterval(loadAll, 6000);
    return () => clearInterval(timer);
  }, [loadAll]);

  useEffect(() => {
    let ws;
    try {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onmessage = () => loadAll();
    } catch {
      setWsConnected(false);
    }
    return () => { if (ws) ws.close(); };
  }, [loadAll]);

  const win = latest?.aligned_window || {};
  const onlineCount = devices.filter((d) => d.status === "online").length;
  const activeAlerts = alerts.filter((a) => !a.resolved);
  const highRisks = risks.filter((r) => r.risk_level === "High");
  const modRisks = risks.filter((r) => r.risk_level === "Moderate");
  const overallStatus = highRisks.length > 0 ? "High" : modRisks.length > 0 ? "Moderate" : win.surface_temp_c ? "Low" : "Insufficient Data";

  const handleAck = async (id) => {
    await LivestockAPI.acknowledgeAlert(id);
    loadAll();
  };

  const handleResolve = async (id) => {
    await LivestockAPI.resolveAlert(id);
    loadAll();
  };

  const chartData = history.map((h) => ({
    time: h.window_end ? h.window_end.slice(11, 19) : "",
    temp: h.surface_temp_c,
    resp: h.respiration_est_bpm,
    act: h.activity_index,
    asym: h.gait_asymmetry_pct,
    thi: h.thi,
  }));

  return (
    <div className="min-h-screen flex bg-[#06130d] text-emerald-50">
      {/* Left Sidebar */}
      <aside className="w-64 shrink-0 bg-[#081911] border-r border-emerald-900/50 hidden lg:flex flex-col justify-between p-4">
        <div>
          <div className="flex items-center gap-2.5 px-2 py-3 border-b border-emerald-900/50">
            <div className="h-9 w-9 rounded-lg bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
              <HeartPulse className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-sm tracking-wide text-white">Livestock AI</div>
              <div className="text-[11px] text-emerald-400">NSUT ECE Multi-Sensor</div>
            </div>
          </div>
          <nav className="mt-4 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition ${
                    active
                      ? "bg-emerald-600/25 text-emerald-200 border border-emerald-500/40"
                      : "text-emerald-400/80 hover:bg-emerald-950/60 hover:text-white"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                  {item.id === "alerts" && activeAlerts.length > 0 && (
                    <span className="ml-auto rounded-full bg-red-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                      {activeAlerts.length}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>
        <div className="rounded-lg bg-[#0c2318] border border-emerald-900/50 p-3 text-[11px] text-emerald-300/80">
          <div className="font-semibold text-emerald-200">Data Source Separation</div>
          <p className="mt-1">Simulated scenarios are strictly isolated from actual hardware telemetry.</p>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="bg-[#081911]/90 backdrop-blur border-b border-emerald-900/50 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <select
              value={animalId}
              onChange={(e) => setAnimalId(e.target.value)}
              className="rounded-lg bg-[#0d261b] border border-emerald-700/60 px-3 py-1.5 text-xs font-semibold text-white"
            >
              {(animals.length ? animals : [{ animal_id: "A01", name: "Gauri (A01)" }]).map((a) => (
                <option key={a.animal_id} value={a.animal_id}>
                  {a.animal_id} — {a.name}
                </option>
              ))}
            </select>

            <div className="flex rounded-lg bg-[#0d261b] p-0.5 border border-emerald-800/60 text-xs">
              <button
                onClick={() => setSourceType("actual")}
                className={`px-3 py-1 rounded-md font-medium transition ${
                  sourceType === "actual" ? "bg-emerald-600 text-white" : "text-emerald-300"
                }`}
              >
                Actual Hardware
              </button>
              <button
                onClick={() => setSourceType("simulated")}
                className={`px-3 py-1 rounded-md font-medium transition ${
                  sourceType === "simulated" ? "bg-amber-600 text-white" : "text-emerald-300"
                }`}
              >
                Simulated Scenarios
              </button>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border ${wsConnected ? "bg-emerald-950 text-emerald-300 border-emerald-700" : "bg-slate-900 text-slate-400 border-slate-700"}`}>
              <Radio className="w-3.5 h-3.5" />
              {wsConnected ? "WS Live" : "Polling 6s"}
            </span>
            <button
              onClick={loadAll}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800/40 hover:bg-emerald-700/50 border border-emerald-700/50 px-3 py-1.5 text-emerald-100"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
          </div>
        </header>

        {/* Mobile Nav Pills */}
        <div className="flex lg:hidden overflow-x-auto gap-1.5 px-4 py-2 bg-[#081911] border-b border-emerald-900/40">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`shrink-0 px-3 py-1 rounded-full text-xs ${
                activeTab === item.id ? "bg-emerald-600 text-white" : "bg-[#0d261b] text-emerald-300"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="p-4 md:p-6 space-y-6 max-w-7xl w-full mx-auto">
          {error && (
            <div className="rounded-xl border border-red-700/60 bg-red-950/40 p-4 text-xs text-red-200">
              {error}
            </div>
          )}

          {sourceType === "simulated" && (
            <div className="rounded-xl border border-amber-600/50 bg-amber-950/30 px-4 py-2.5 text-xs text-amber-200 flex items-center justify-between">
              <span><strong>SIMULATION VIEW ACTIVE:</strong> Displaying clearly labelled software-generated test scenarios (`source_type=simulated`). Never mixed with actual animal telemetry.</span>
            </div>
          )}

          {/* A. Animal Overview Banner */}
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4">
              <div className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">Animal Subject</div>
              <div className="text-xl font-bold text-white mt-1">{animalDetail?.name || "Gauri (A01)"}</div>
              <div className="text-xs text-emerald-300/80 mt-1">{animalDetail?.breed || "Sahiwal Cross"} • {animalDetail?.age_years || 3.5} yrs</div>
            </div>

            <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4">
              <div className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">Overall Health Assessment</div>
              <div className="mt-1 flex items-center gap-2">
                <span className={`px-2.5 py-0.5 rounded-full text-sm font-bold border ${badgeStyle(overallStatus)}`}>
                  {overallStatus}
                </span>
              </div>
              <div className="text-xs text-emerald-300/80 mt-2">
                Confidence: {win.data_confidence ?? 0}% • Mode: {devices[0]?.monitoring_mode || "Normal"}
              </div>
            </div>

            <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4">
              <div className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">Connected Nodes</div>
              <div className="text-xl font-bold text-white mt-1">{onlineCount} / {devices.length || 4} Online</div>
              <div className="text-xs text-emerald-300/80 mt-1">Collar + Left/Right Legs + Farm Unit</div>
            </div>

            <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4">
              <div className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">Active Explainable Alerts</div>
              <div className="text-xl font-bold text-white mt-1">{activeAlerts.length} Unresolved</div>
              <div className="text-xs text-emerald-300/80 mt-1">Last window: {win.window_end ? win.window_end.slice(11, 19) + " UTC" : "Awaiting data"}</div>
            </div>
          </section>

          {/* Primary Dashboard View */}
          {(activeTab === "dashboard" || activeTab === "animals") && (
            <>
              {/* C. Live Multi-Sensor Telemetry */}
              <section className="space-y-3">
                <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Live Multi-Sensor Telemetry ({sourceType})</h2>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">Surface Temp (DS18B20)</div>
                    <div className="text-lg font-bold text-white mt-1">{win.surface_temp_c != null ? `${win.surface_temp_c.toFixed(2)} °C` : "--"}</div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">Contact surface only</div>
                  </div>
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">Respiration Est (FSR402)</div>
                    <div className="text-lg font-bold text-white mt-1">{win.respiration_est_bpm != null ? `${win.respiration_est_bpm.toFixed(1)} bpm` : "--"}</div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">Coughs (INMP441): {win.cough_count ?? "--"}</div>
                  </div>
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">Collar Activity (MPU6050)</div>
                    <div className="text-lg font-bold text-white mt-1">{win.activity_index != null ? win.activity_index.toFixed(1) : "--"}</div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">Accel: {win.accel_mag != null ? `${win.accel_mag.toFixed(2)} m/s²` : "--"}</div>
                  </div>
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">Bilateral Gait (L / R)</div>
                    <div className="text-lg font-bold text-white mt-1">
                      {win.left_step_activity != null ? win.left_step_activity.toFixed(0) : "--"} / {win.right_step_activity != null ? win.right_step_activity.toFixed(0) : "--"}
                    </div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">Asymmetry: {win.gait_asymmetry_pct != null ? `${win.gait_asymmetry_pct}%` : "--"}</div>
                  </div>
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">Barn Env (DHT22)</div>
                    <div className="text-lg font-bold text-white mt-1">{win.ambient_temp_c != null ? `${win.ambient_temp_c.toFixed(1)} °C` : "--"}</div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">RH: {win.ambient_humidity_pct ?? "--"}% | THI: {win.thi ?? "--"}</div>
                  </div>
                  <div className="rounded-xl bg-[#0b1f16] border border-emerald-900/50 p-3.5">
                    <div className="text-[11px] text-emerald-400">GPS Fix (NEO-6M)</div>
                    <div className="text-sm font-bold text-white mt-1 font-mono">
                      {win.gps_valid ? `${win.gps_lat?.toFixed(4)}, ${win.gps_lon?.toFixed(4)}` : "No Fix"}
                    </div>
                    <div className="text-[10px] text-emerald-400/70 mt-1">{win.gps_valid ? "Valid Satellite Fix" : "Outdoor sky required"}</div>
                  </div>
                </div>
              </section>

              {/* D. Eight Condition-Specific Risk Cards */}
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Eight Health & Welfare Risk Modules</h2>
                  <span className="text-[11px] text-emerald-400/80">Risk scores (0–100) represent anomaly severity, not disease probability</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                  {risks.map((r) => (
                    <div key={r.condition_name} className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 flex flex-col justify-between">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <div className="text-xs font-bold text-white">{r.condition_name}</div>
                          <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${badgeStyle(r.risk_level)}`}>
                            {r.risk_level}
                          </span>
                        </div>
                        <div className="mt-2 text-lg font-mono font-bold text-emerald-200">
                          {r.risk_score != null ? `${r.risk_score} / 100` : "N/A"}
                        </div>
                        <div className="mt-1.5 text-[11px] text-emerald-300/80 line-clamp-2">
                          {Object.entries(r.evidence || {}).map(([k, v]) => `${k}: ${v}`).join(" • ")}
                        </div>
                      </div>
                      <div className="mt-3 pt-2 border-t border-emerald-900/40 flex justify-between text-[10px] text-emerald-400">
                        <span>Conf: {r.confidence}%</span>
                        <span>{r.model_version}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* E. Explainable Alerts & F. Historical Trends */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300 flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4" /> Explainable Health Alerts
                  </h2>
                  {activeAlerts.length === 0 ? (
                    <div className="text-xs text-emerald-400/80 py-6 text-center">No unresolved Moderate/High alerts for this view.</div>
                  ) : (
                    <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                      {activeAlerts.map((al) => (
                        <div key={al.id} className="rounded-lg bg-[#081610] border border-emerald-800/60 p-3.5 space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-xs text-white">{al.title}</span>
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${badgeStyle(al.severity)}`}>{al.severity}</span>
                          </div>
                          <div className="text-xs text-emerald-200"><strong>Evidence:</strong> {al.evidence_summary}</div>
                          <div className="text-[11px] text-emerald-300/80"><strong>Baseline:</strong> {al.baseline_comparison}</div>
                          <div className="text-[11px] text-amber-200/90"><strong>Action:</strong> {al.recommended_action}</div>
                          <div className="flex items-center justify-between pt-1">
                            <span className="text-[10px] text-emerald-400">Conf: {al.confidence}% • {al.created_at?.slice(11, 19)} UTC</span>
                            <div className="flex gap-2">
                              {!al.acknowledged && (
                                <button onClick={() => handleAck(al.id)} className="px-2.5 py-1 rounded bg-emerald-800/60 hover:bg-emerald-700 text-[11px] text-white">
                                  Acknowledge
                                </button>
                              )}
                              <button onClick={() => handleResolve(al.id)} className="px-2.5 py-1 rounded bg-teal-800/60 hover:bg-teal-700 text-[11px] text-white">
                                Resolve
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Multi-Sensor Trend History</h2>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#133827" />
                        <XAxis dataKey="time" stroke="#6ee7b7" fontSize={10} />
                        <YAxis stroke="#6ee7b7" fontSize={10} />
                        <Tooltip contentStyle={{ backgroundColor: "#081911", borderColor: "#065f46", fontSize: "12px" }} />
                        <Legend wrapperStyle={{ fontSize: "11px" }} />
                        <Line type="monotone" dataKey="temp" name="Surface Temp (°C)" stroke="#34d399" dot={false} strokeWidth={2} />
                        <Line type="monotone" dataKey="resp" name="Resp Est (bpm)" stroke="#fbbf24" dot={false} strokeWidth={2} />
                        <Line type="monotone" dataKey="act" name="Activity Index" stroke="#38bdf8" dot={false} strokeWidth={2} />
                        <Line type="monotone" dataKey="asym" name="Gait Asym (%)" stroke="#f87171" dot={false} strokeWidth={2} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </section>
              </div>
            </>
          )}

          {/* Health Analytics & Individual Baseline */}
          {activeTab === "analytics" && (
            <section className="space-y-4">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Individual Animal Baseline Analytics (Gap 1)</h2>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {baselines.map((b) => (
                  <div key={b.metric_name} className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="font-bold text-xs text-white">{b.metric_name}</span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] border ${badgeStyle(b.status)}`}>{b.status}</span>
                    </div>
                    <div className="text-xs text-emerald-200">
                      Median: <strong>{b.median_val ?? "--"}</strong> | IQR: <strong>{b.iqr_val ?? "--"}</strong>
                    </div>
                    <div className="w-full bg-emerald-950 rounded-full h-2">
                      <div className="bg-emerald-500 h-2 rounded-full" style={{ width: `${b.learning_progress_pct || 0}%` }} />
                    </div>
                    <div className="text-[11px] text-emerald-400">
                      Samples: {b.sample_count} ({b.learning_progress_pct}% ready)
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Feeding Station */}
          {activeTab === "feeding" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">RFID + Load Cell Feeding Station</h2>
              {feeding.length === 0 ? (
                <div className="text-xs text-emerald-400/80">No RFID feeding sessions recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="text-emerald-400 border-b border-emerald-900">
                      <tr><th className="py-2">Time</th><th>RFID UID</th><th>Start (g)</th><th>End (g)</th><th>Consumed (g)</th></tr>
                    </thead>
                    <tbody>
                      {feeding.map((f) => (
                        <tr key={f.id} className="border-b border-emerald-950">
                          <td className="py-2">{f.started_at}</td><td>{f.rfid_uid || "A01"}</td><td>{f.hopper_start_g}</td><td>{f.hopper_end_g}</td><td>{f.feed_consumed_g}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {/* Drinking Station (Load Cell + HX711 ONLY) */}
          {activeTab === "drinking" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Drinking Station (Separate Load Cell + HX711 Only)</h2>
              <div className="rounded-lg border border-amber-600/50 bg-amber-950/30 p-3 text-xs text-amber-200">
                Status: <strong>{drinking?.status || "Pending HW"}</strong> — Uses separate Load Cell + HX711 only (no ZJ-S201 water flow sensor).
              </div>
            </section>
          )}

          {/* Behaviour & Welfare Monitoring */}
          {activeTab === "behaviour" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Behaviour & Welfare Events (Gap 7)</h2>
              {events.length === 0 ? (
                <div className="text-xs text-emerald-400/80">No abnormal behaviour events logged in this mode.</div>
              ) : (
                <div className="space-y-2">
                  {events.map((ev) => (
                    <div key={ev.id} className="rounded-lg bg-[#081610] border border-emerald-900 p-3 text-xs flex justify-between items-center">
                      <div>
                        <div className="font-bold text-white">{ev.event_type}</div>
                        <div className="text-emerald-300/80 mt-0.5">{ev.evidence_json}</div>
                      </div>
                      <span className={`px-2 py-0.5 rounded-full border ${badgeStyle(ev.severity)}`}>{ev.severity}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* GPS & Location */}
          {activeTab === "gps" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">NEO-6M GPS Tracking & Movement Map</h2>
              <GpsMap locationData={locationData} />
            </section>
          )}

          {/* Alerts Dedicated View */}
          {activeTab === "alerts" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">All Explainable Alerts History</h2>
              {alerts.map((al) => (
                <div key={al.id} className="rounded-lg bg-[#081610] border border-emerald-900 p-3 text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="font-bold text-white">{al.title}</span>
                    <span className={`px-2 py-0.5 rounded-full border ${badgeStyle(al.resolved ? "Low" : al.severity)}`}>
                      {al.resolved ? "Resolved" : al.severity}
                    </span>
                  </div>
                  <div className="text-emerald-200">{al.evidence_summary}</div>
                  <div className="text-amber-200">{al.recommended_action}</div>
                </div>
              ))}
            </section>
          )}

          {/* Reports & Dataset Summary */}
          {activeTab === "reports" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-4">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Dataset & Cross-Condition Validation Summary (Gap 8)</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-lg bg-[#081610] p-3 border border-emerald-900">
                  <div className="text-emerald-400">Actual Windows</div>
                  <div className="text-lg font-bold text-white mt-1">{datasetSummary?.actual_aligned_windows ?? 0}</div>
                </div>
                <div className="rounded-lg bg-[#081610] p-3 border border-emerald-900">
                  <div className="text-emerald-400">Simulated Windows</div>
                  <div className="text-lg font-bold text-white mt-1">{datasetSummary?.simulated_aligned_windows ?? 0}</div>
                </div>
                <div className="rounded-lg bg-[#081610] p-3 border border-emerald-900">
                  <div className="text-emerald-400">Observation Days</div>
                  <div className="text-lg font-bold text-white mt-1">{datasetSummary?.actual_observation_days ?? 0}</div>
                </div>
                <div className="rounded-lg bg-[#081610] p-3 border border-emerald-900">
                  <div className="text-emerald-400">Evaluations Logged</div>
                  <div className="text-lg font-bold text-white mt-1">{modelPerf.length}</div>
                </div>
              </div>
              {modelPerf.map((m) => (
                <div key={m.id} className="rounded-lg bg-[#081610] p-3 border border-emerald-900 text-xs">
                  <div className="font-bold text-white">{m.dataset_scope.toUpperCase()} — {m.model_version}</div>
                  <div className="text-emerald-300 mt-1">
                    Samples: {m.sample_count} | Precision: {m.precision_score ?? "N/A"} | Recall: {m.recall_score ?? "N/A"} | F1: {m.f1_score ?? "N/A"}
                  </div>
                  <div className="text-emerald-400/80 mt-1">{m.notes}</div>
                </div>
              ))}
            </section>
          )}

          {/* Research Intelligence Page (All 8 Survey Gaps) */}
          {activeTab === "research" && (
            <section className="space-y-4">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Eight Survey Research Gaps — Implementation & Limitations</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {RESEARCH_GAPS.map((g) => (
                  <div key={g.id} className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-2">
                    <div className="flex justify-between items-start gap-2">
                      <div className="font-bold text-xs text-white">Gap {g.id}: {g.title}</div>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] border ${badgeStyle(g.status)}`}>{g.status}</span>
                    </div>
                    <div className="text-xs text-emerald-200"><strong>Method:</strong> {g.algo}</div>
                    <div className="text-[11px] text-amber-200/90"><strong>Known Limitation:</strong> {g.limit}</div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Device Management */}
          {activeTab === "devices" && (
            <section className="space-y-4">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">Hardware Nodes & Sensor Inventory</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {devices.map((d) => (
                  <div key={d.device_id} className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-2">
                    <div className="flex justify-between items-center">
                      <div>
                        <div className="font-bold text-sm text-white">{d.device_name}</div>
                        <div className="text-[11px] text-emerald-400">{d.device_id} • {d.mcu_type}</div>
                      </div>
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs border ${badgeStyle(d.status)}`}>
                        {d.status === "online" ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
                        {d.status}
                      </span>
                    </div>
                    <div className="text-xs text-emerald-300/80">
                      Mode: <strong>{d.monitoring_mode}</strong> ({d.sampling_interval_s}s) • Last Seen: {d.last_seen_at || "Never"}
                    </div>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {(d.sensors || []).map((s) => (
                        <span key={s.sensor_id} className={`px-2 py-0.5 rounded text-[10px] border ${s.is_wired ? "bg-emerald-950 border-emerald-800 text-emerald-200" : "bg-amber-950 border-amber-800 text-amber-200"}`}>
                          {s.sensor_model} ({s.is_wired ? "Wired" : "Pending HW"})
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Settings */}
          {activeTab === "settings" && (
            <section className="rounded-xl bg-[#0b1f16] border border-emerald-900/60 p-4 space-y-3 text-xs">
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">System Security & Architecture Settings</h2>
              <div className="flex items-center gap-2 text-emerald-200">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Blynk authentication tokens are isolated strictly in backend <code>.env</code> (zero secrets in React).</span>
              </div>
              <div className="flex items-center gap-2 text-emerald-200">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Drinking station configured for separate Load Cell + HX711 only (no ZJ-S201 flow sensor).</span>
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}