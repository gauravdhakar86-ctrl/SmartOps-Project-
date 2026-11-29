

import { useEffect, useState } from "react";
import Login from "./Login";
import { apiFetch, getAccessToken, clearSession } from "./api";

import {
  Activity,
  Server,
  Cpu,
  HardDrive,
  MemoryStick,
  Bell,
  ShieldCheck,
  RefreshCw,
  LayoutDashboard,
  AlertTriangle,
  Zap,
  CheckCircle,
  History,
  FileText,
  LogOut
} from "lucide-react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  AreaChart,
  Area
} from "recharts";

const API = "http://127.0.0.1:8000";

// ===============================
// METRIC CARD
// ===============================

function MetricCard({ title, value, icon: Icon, color, subtitle }) {
  return (
    <div className="metric-card">
      <div className="metric-heading">
        <span>{title}</span>
        <div className={`metric-icon ${color}`}>
          <Icon size={21} />
        </div>
      </div>

      <div className="metric-value">
        {value ?? "--"}
        <small>%</small>
      </div>

      <div className="metric-subtitle">{subtitle}</div>
    </div>
  );
}

// ===============================
// ALERT HISTORY PAGE
// ===============================

function AlertHistory() {
  const [filter, setFilter] = useState("ALL");
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadAlerts(showLoader = false) {
    try {
      if (showLoader) setLoading(true);

      const response = await apiFetch(`/alerts?status=ALL&limit=500`);

      if (!response.ok) {
        throw new Error(`Alert API returned ${response.status}`);
      }

      const data = await response.json();

      setAlerts(data.alerts || []);
      setError("");

    } catch (err) {
      setError(
        `${err.message}. Check that FastAPI is running.`
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAlerts(true);

    const timer = setInterval(
      () => loadAlerts(false),
      5000
    );

    return () => clearInterval(timer);
  }, []);

  const activeCount = alerts.filter(
    (alert) => alert.status === "ACTIVE"
  ).length;

  const resolvedCount = alerts.filter(
    (alert) => alert.status === "RESOLVED"
  ).length;

  // Older records without a reliable hostname are retained for manual review.
  const isLegacyAlert = (alert) => {
    const hostname = String(alert.hostname || "").trim().toUpperCase();
    return hostname === "" || hostname === "UNKNOWN";
  };

  const legacyCount = alerts.filter(isLegacyAlert).length;

  const visibleAlerts = alerts.filter((alert) => {
    if (filter === "ALL") return true;
    if (filter === "LEGACY") return isLegacyAlert(alert);
    return alert.status === filter;
  });

  function formatDate(value) {
    if (!value) return "--";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleString();
  }

  return (
    <div className="history-page">

      <style>{`
        .history-stats {
          display: grid;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          gap: 17px;
          margin-bottom: 22px;
        }

        .history-panel {
          min-height: 350px;
        }

        .history-filters {
          display: flex;
          gap: 10px;
          margin-bottom: 20px;
          flex-wrap: wrap;
        }

        .history-filter {
          background: #17243a;
          border: 1px solid #34445e;
          color: #aab7ca;
          border-radius: 8px;
          padding: 10px 17px;
        }

        .history-filter.active {
          background: #1e3a68;
          border-color: #4b83d5;
          color: #8bb9ff;
        }

        .history-table-wrapper {
          width: 100%;
          overflow-x: auto;
        }

        .history-table {
          width: 100%;
          border-collapse: collapse;
          min-width: 900px;
          font-size: 12px;
        }

        .history-table th,
        .history-table td {
          text-align: left;
          padding: 15px 12px;
          border-bottom: 1px solid #29364a;
        }

        .history-table th {
          color: #8291a8;
        }

        .history-table td {
          color: #dce6f5;
        }

        .history-table td small {
          display: block;
          color: #8291a8;
          margin-top: 5px;
          max-width: 230px;
          overflow-wrap: anywhere;
        }

        .severity-badge,
        .status-badge {
          display: inline-block;
          padding: 5px 9px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
        }

        .severity-badge.warning {
          background: #473321;
          color: #f6ad60;
        }

        .severity-badge.critical {
          background: #482326;
          color: #ff9999;
        }

        .status-badge.active {
          background: #482326;
          color: #ff9999;
        }

        .status-badge.resolved {
          background: #173d35;
          color: #4bd4a3;
        }

        .server-badge {
          display: inline-block;
          padding: 5px 9px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
          white-space: nowrap;
        }

        .server-badge.current {
          background: #173d35;
          color: #75dfb8;
        }

        .server-badge.legacy {
          background: #473321;
          color: #f6c17e;
        }

        .self-healing-intro {
          display: grid;
          gap: 16px;
          color: #cbd5e1;
          line-height: 1.7;
        }

        .self-healing-intro h2 {
          color: #e8eef8;
        }

        .self-healing-status {
          display: flex;
          flex-wrap: wrap;
          gap: 10px;
        }

        .self-healing-note {
          color: #91a1b8;
          font-size: 13px;
        }

        @media (max-width: 750px) {
          .history-stats {
            grid-template-columns: 1fr;
          }
        }
      `}</style>

      <header className="topbar">
        <div>
          <h2>Alert Management</h2>
          <p>
            Review active incidents and resolved server alerts
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={() => loadAlerts(true)}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </header>

      {error && (
        <div className="error-banner">
          <AlertTriangle size={18} />
          {error}
        </div>
      )}

      <section className="history-stats">

        <div className="metric-card">
          <div className="metric-heading">
            <span>Active Alerts</span>
            <Bell size={20} />
          </div>

          <div className="metric-value">{activeCount}</div>

          <div className="metric-subtitle">
            Unresolved incidents
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Resolved Alerts</span>
            <CheckCircle size={20} />
          </div>

          <div className="metric-value">{resolvedCount}</div>

          <div className="metric-subtitle">
            Recovered incidents
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Total Alerts</span>
            <History size={20} />
          </div>

          <div className="metric-value">{alerts.length}</div>

          <div className="metric-subtitle">
            Stored alert records
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Legacy Alerts</span>
            <AlertTriangle size={20} />
          </div>

          <div className="metric-value">{legacyCount}</div>

          <div className="metric-subtitle">
            Missing or unknown hostname · Review required
          </div>
        </div>

      </section>

      <section className="panel history-panel">

        <div className="panel-heading">
          <div>
            <h3>Alert History</h3>
            <p>Automatically refreshes every 5 seconds</p>
          </div>

          <History size={20} />
        </div>

        <div className="history-filters">
          {["ALL", "ACTIVE", "RESOLVED", "LEGACY"].map((item) => (
            <button
              key={item}
              className={`history-filter ${
                filter === item ? "active" : ""
              }`}
              onClick={() => setFilter(item)}
            >
              {item === "ALL"
                ? "All Alerts"
                : item === "LEGACY"
                  ? "Legacy / Needs Review"
                  : item}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="empty-state">
            Loading alert history...
          </div>

        ) : visibleAlerts.length === 0 ? (
          <div className="empty-state">
            {filter === "ALL"
              ? "No alerts found."
              : filter === "LEGACY"
                ? "No legacy alerts found."
                : `No ${filter.toLowerCase()} alerts found.`}
          </div>

        ) : (
          <div className="history-table-wrapper">
            <table className="history-table">

              <thead>
                <tr>
                  <th>ID</th>
                  <th>Alert</th>
                  <th>Server</th>
                  <th>Severity</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Resolved</th>
                </tr>
              </thead>

              <tbody>
                {visibleAlerts.map((alert) => (
                  <tr key={alert.id}>
                    <td>#{alert.id}</td>

                    <td>
                      <strong>{alert.alert_type}</strong>
                      <small>{alert.message}</small>
                    </td>

                    <td>
                      {isLegacyAlert(alert) ? (
                        <>
                          <span className="server-badge legacy">
                            LEGACY / NEEDS REVIEW
                          </span>
                          <small>Hostname: {alert.hostname || "Missing"}</small>
                        </>
                      ) : (
                        <>
                          <span className="server-badge current">
                            CURRENT SERVER
                          </span>
                          <small>{alert.hostname}</small>
                        </>
                      )}
                    </td>

                    <td>
                      <span
                        className={`severity-badge ${
                          (alert.severity || "warning").toLowerCase()
                        }`}
                      >
                        {alert.severity || "WARNING"}
                      </span>
                    </td>

                    <td>
                      <span
                        className={`status-badge ${
                          (alert.status || "active").toLowerCase()
                        }`}
                      >
                        {alert.status || "ACTIVE"}
                      </span>
                    </td>

                    <td>{formatDate(alert.created_at)}</td>
                    <td>{formatDate(alert.resolved_at)}</td>
                  </tr>
                ))}
              </tbody>

            </table>
          </div>
        )}

      </section>
    </div>
  );
}

// ===============================
// SMARTOPS INTELLIGENCE PANEL
// ===============================

function IntelligencePanel() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [lastChecked, setLastChecked] = useState(null);

  async function runIntelligenceAnalysis() {
    try {
      setLoading(true);
      setError("");

      const response = await apiFetch(`/intelligence/analyze`);

      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));

        throw new Error(
          detail.detail ||
          `Intelligence API returned ${response.status}`
        );
      }

      const data = await response.json();

      if (!data.analysis) {
        throw new Error(
          "The API response did not contain analysis data."
        );
      }

      setResult(data.analysis);
      setLastChecked(new Date());

    } catch (err) {
      setError(
        `${err.message}. Confirm that the backend and monitoring agent are running.`
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runIntelligenceAnalysis();
  }, []);

  const analysis = result;

  const metrics = analysis?.metrics || {};
  const findings = analysis?.findings || [];
  const processes = analysis?.processes || [];
  const recommendations = analysis?.recommendations || [];

  const statusClass =
    analysis?.overall_status === "CRITICAL"
      ? "critical"
      : analysis?.overall_status === "NEEDS ATTENTION"
        ? "warning"
        : "healthy";

  return (
    <div className="recovery-page">

      <style>{`
        .intel-status {
          display: inline-flex;
          align-items: center;
          border-radius: 7px;
          padding: 7px 11px;
          font-size: 11px;
          font-weight: 800;
          letter-spacing: .3px;
        }

        .intel-status.healthy {
          background: #173d35;
          color: #75dfb8;
        }

        .intel-status.warning {
          background: #473321;
          color: #f6c17e;
        }

        .intel-status.critical {
          background: #482326;
          color: #ff9999;
        }

        .intel-metric-grid {
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 16px;
          margin: 18px 0;
        }

        .intel-metric-value {
          font-size: 27px;
          font-weight: 800;
          color: #e8eef8;
          margin-top: 12px;
        }

        .intel-detail {
          color: #91a1b8;
          font-size: 12px;
          margin-top: 6px;
        }

        .intel-findings {
          display: grid;
          gap: 10px;
        }

        .intel-finding {
          display: flex;
          align-items: flex-start;
          gap: 12px;
          padding: 13px;
          border: 1px solid #34445e;
          background: #17243a;
          border-radius: 9px;
          color: #dce6f5;
        }

        .intel-finding small {
          display: block;
          margin-top: 5px;
          color: #aab7ca;
        }

        .intel-table-wrap {
          width: 100%;
          overflow-x: auto;
        }

        .intel-table {
          width: 100%;
          min-width: 650px;
          border-collapse: collapse;
          font-size: 12px;
        }

        .intel-table th,
        .intel-table td {
          text-align: left;
          padding: 13px 12px;
          border-bottom: 1px solid #29364a;
        }

        .intel-table th {
          color: #8291a8;
        }

        .intel-table td {
          color: #dce6f5;
        }

        .intel-tag {
          display: inline-block;
          padding: 5px 8px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 800;
          background: #26364d;
          color: #a9bdd8;
        }

        .intel-tag.warning {
          background: #473321;
          color: #f6c17e;
        }

        .intel-tag.protected {
          background: #173d35;
          color: #7bd9b5;
        }

        .intel-recommendation {
          color: #cbd5e1;
          padding: 12px 14px;
          border-left: 3px solid #5796ff;
          background: #17243a;
          border-radius: 5px;
          margin-top: 9px;
          font-size: 13px;
          line-height: 1.6;
        }

        .intel-empty {
          color: #91a1b8;
          text-align: center;
          padding: 20px;
          font-size: 13px;
        }

        @media (max-width: 750px) {
          .intel-metric-grid {
            grid-template-columns: 1fr;
          }
        }
      `}</style>

      <header className="topbar">
        <div>
          <h2>SmartOps Intelligence Engine</h2>
          <p>
            Intelligent system diagnostics and process analysis
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={runIntelligenceAnalysis}
          disabled={loading}
        >
          <RefreshCw size={16} />
          {loading
            ? "Analyzing..."
            : "Run Intelligence Analysis"}
        </button>
      </header>

      {error && (
        <div className="error-banner">
          <AlertTriangle size={18} />
          {error}
        </div>
      )}

      <section className="panel">

        <div className="panel-heading">
          <div>
            <h3>Overall System Intelligence</h3>

            <p>
              {lastChecked
                ? `Last analyzed ${lastChecked.toLocaleTimeString()}`
                : "Waiting for analysis"}
            </p>
          </div>

          {analysis ? (
            <span className={`intel-status ${statusClass}`}>
              {analysis.overall_status}
            </span>
          ) : (
            <Activity size={20} />
          )}
        </div>

        {loading && !analysis ? (
          <div className="intel-empty">
            Analyzing system resources...
          </div>

        ) : analysis ? (
          <>
            <div className="intel-metric-grid">

              {[
                { name: "CPU Usage", value: metrics.cpu },
                { name: "RAM Usage", value: metrics.ram },
                { name: "Disk Usage", value: metrics.disk }
              ].map((item) => (
                <div className="metric-card" key={item.name}>

                  <div className="metric-heading">
                    <span>{item.name}</span>
                    <Activity size={19} />
                  </div>

                  <div className="intel-metric-value">
                    {Number(item.value ?? 0).toFixed(1)}%
                  </div>

                  <div className="intel-detail">
                    Current resource utilization
                  </div>

                </div>
              ))}

            </div>

            <div className="recovery-safe-note">
              <ShieldCheck size={16} />
              Analysis-only mode: SmartOps does not terminate or modify processes.
            </div>

            <h3 style={{ marginBottom: 12 }}>
              Detected Findings
            </h3>

            <div className="intel-findings">

              {findings.length ? (
                findings.map((finding, index) => (
                  <div
                    className="intel-finding"
                    key={`${finding.resource}-${index}`}
                  >
                    <AlertTriangle size={19} />

                    <div>
                      <strong>
                        {finding.resource}: {finding.severity}
                      </strong>

                      <small>
                        Usage is{" "}
                        {Number(finding.usage_percent).toFixed(1)}%
                      </small>
                    </div>
                  </div>
                ))
              ) : (
                <div className="intel-empty">
                  No resource warnings detected.
                </div>
              )}

            </div>
          </>

        ) : (
          <div className="intel-empty">
            No intelligence results yet. Select Run Intelligence Analysis.
          </div>
        )}

      </section>

      <section className="panel" style={{ marginTop: 18 }}>

        <div className="panel-heading">
          <div>
            <h3>Intelligent Process Analysis</h3>
            <p>
              Processes classified by resource usage and safety status
            </p>
          </div>

          <MemoryStick size={20} />
        </div>

        {!processes.length ? (
          <div className="intel-empty">
            No process analysis data available.
          </div>
        ) : (
          <div className="intel-table-wrap">

            <table className="intel-table">

              <thead>
                <tr>
                  <th>Process</th>
                  <th>PID</th>
                  <th>Memory</th>
                  <th>Classification</th>
                  <th>Recommendation</th>
                </tr>
              </thead>

              <tbody>
                {processes.map((process) => {

                  const classification =
                    process.classification || "NORMAL";

                  const tagClass =
                    classification === "PROTECTED"
                      ? "protected"
                      : classification === "HIGH MEMORY"
                        ? "warning"
                        : "";

                  return (
                    <tr
                      key={`${process.pid}-${process.name}`}
                    >
                      <td>
                        <strong>{process.name}</strong>
                      </td>

                      <td>{process.pid}</td>

                      <td>
                        {Number(process.memory_mb).toFixed(2)} MB
                      </td>

                      <td>
                        <span className={`intel-tag ${tagClass}`}>
                          {classification}
                        </span>
                      </td>

                      <td>
                        {process.recommendation || "Review manually"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>

            </table>

          </div>
        )}

      </section>

      <section className="panel" style={{ marginTop: 18 }}>

        <div className="panel-heading">
          <div>
            <h3>Intelligence Recommendations</h3>
            <p>Suggested actions for manual review</p>
          </div>

          <ShieldCheck size={20} />
        </div>

        {recommendations.length ? (
          recommendations.map((recommendation, index) => (
            <div
              className="intel-recommendation"
              key={index}
            >
              {recommendation}
            </div>
          ))
        ) : (
          <div className="intel-empty">
            No recommendations available.
          </div>
        )}

        <div className="intel-detail" style={{ marginTop: 14 }}>
          Mode: {analysis?.mode || "ANALYSIS_ONLY"} ·
          Execution performed:{" "}
          {analysis?.execution_performed ? "Yes" : "No"}
        </div>

      </section>

    </div>
  );
}

// ===============================
// RAM RECOVERY PANEL
// ===============================

function RecoveryPanel() {
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [lastChecked, setLastChecked] = useState(null);

  async function runAnalysis() {
    try {
      setLoading(true);
      setError("");

      const response = await apiFetch(`/recovery/analyze`);

      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));

        throw new Error(
          detail.detail || `API returned ${response.status}`
        );
      }

      const data = await response.json();

      setAnalysis(data);
      setLastChecked(new Date());

    } catch (err) {
      setError(
        `${err.message}. Check that the SmartOps API is running.`
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runAnalysis();
  }, []);

  const processes = analysis?.top_processes || [];

  const candidates =
    analysis?.high_memory_candidates || [];

  return (
    <div className="recovery-page">

      <style>{`
        .recovery-stats {
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 16px;
          margin-bottom: 20px;
        }

        .recovery-table-wrap {
          width: 100%;
          overflow-x: auto;
        }

        .recovery-table {
          width: 100%;
          min-width: 650px;
          border-collapse: collapse;
          font-size: 12px;
        }

        .recovery-table th,
        .recovery-table td {
          padding: 14px 12px;
          text-align: left;
          border-bottom: 1px solid #29364a;
        }

        .recovery-table th {
          color: #8291a8;
        }

        .recovery-table td {
          color: #dce6f5;
        }

        .recovery-subtitle {
          color: #8291a8;
          font-size: 12px;
          margin-top: 6px;
        }

        .recovery-safe-note {
          background: #173d35;
          border: 1px solid #286b59;
          color: #8be0c0;
          padding: 13px 15px;
          border-radius: 9px;
          font-size: 12px;
          margin-bottom: 18px;
        }

        .recovery-warning {
          background: #473321;
          color: #f6c17e;
          padding: 5px 8px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
        }

        .recovery-protected {
          background: #173d35;
          color: #7bd9b5;
          padding: 5px 8px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
        }

        .recovery-normal {
          background: #26364d;
          color: #a9bdd8;
          padding: 5px 8px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
        }

        .recovery-empty {
          text-align: center;
          color: #91a1b8;
          padding: 25px;
          font-size: 13px;
        }

        @media (max-width: 750px) {
          .recovery-stats {
            grid-template-columns: 1fr;
          }
        }
      `}</style>

      <header className="topbar">
        <div>
          <h2>RAM Recovery Analysis</h2>

          <p>
            Identify high-memory applications and review safe recommendations
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={runAnalysis}
          disabled={loading}
        >
          <RefreshCw size={16} />
          {loading ? "Analyzing..." : "Run Analysis"}
        </button>
      </header>

      {error && (
        <div className="error-banner">
          <AlertTriangle size={18} />
          {error}
        </div>
      )}

      <div className="recovery-safe-note">
        <ShieldCheck size={16} />
        Analysis-only mode: SmartOps will not stop, kill,
        or modify any process.
      </div>

      <section className="recovery-stats">

        <div className="metric-card">
          <div className="metric-heading">
            <span>Processes Detected</span>
            <Activity size={20} />
          </div>

          <div className="metric-value">
            {analysis ? analysis.total_processes : "--"}
          </div>

          <div className="metric-subtitle">
            Currently running processes
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>High-Memory Candidates</span>
            <AlertTriangle size={20} />
          </div>

          <div className="metric-value">
            {analysis ? candidates.length : "--"}
          </div>

          <div className="metric-subtitle">
            Unprotected processes over threshold
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Processes Listed</span>
            <Server size={20} />
          </div>

          <div className="metric-value">
            {analysis ? processes.length : "--"}
          </div>

          <div className="metric-subtitle">
            Top RAM-consuming processes
          </div>
        </div>

      </section>

      <section className="panel">

        <div className="panel-heading">
          <div>
            <h3>Top RAM-Consuming Processes</h3>

            <p className="recovery-subtitle">
              Sorted by memory usage ·{" "}
              {lastChecked
                ? `Last checked ${lastChecked.toLocaleTimeString()}`
                : "Not checked yet"}
            </p>
          </div>

          <MemoryStick size={20} />
        </div>

        {loading && !analysis ? (
          <div className="recovery-empty">
            Analyzing running processes...
          </div>

        ) : processes.length === 0 ? (
          <div className="recovery-empty">
            No process data available.
            Select Run Analysis to retry.
          </div>

        ) : (
          <div className="recovery-table-wrap">

            <table className="recovery-table">

              <thead>
                <tr>
                  <th>Process</th>
                  <th>PID</th>
                  <th>RAM Usage</th>
                  <th>Classification</th>
                  <th>Recommendation</th>
                </tr>
              </thead>

              <tbody>
                {processes.map((process) => (
                  <tr
                    key={`${process.pid}-${process.name}`}
                  >
                    <td>
                      <strong>{process.name}</strong>
                    </td>

                    <td>{process.pid}</td>

                    <td>
                      {Number(process.memory_mb).toFixed(2)} MB
                    </td>

                    <td>
                      {process.protected ? (
                        <span className="recovery-protected">
                          PROTECTED
                        </span>
                      ) : process.high_memory ? (
                        <span className="recovery-warning">
                          HIGH MEMORY
                        </span>
                      ) : (
                        <span className="recovery-normal">
                          NORMAL
                        </span>
                      )}
                    </td>

                    <td>{process.recommendation}</td>
                  </tr>
                ))}
              </tbody>

            </table>

          </div>
        )}

      </section>

      <section
        className="panel"
        style={{ marginTop: 18 }}
      >

        <div className="panel-heading">
          <div>
            <h3>Recovery Recommendations</h3>

            <p className="recovery-subtitle">
              Review only — no action is executed
            </p>
          </div>

          <ShieldCheck size={20} />
        </div>

        {candidates.length === 0 ? (
          <div className="recovery-empty">
            No unprotected processes currently exceed
            the high-memory threshold.
          </div>

        ) : (
          candidates.map((process) => (
            <div
              className="alert-row"
              key={`candidate-${process.pid}`}
            >
              <AlertTriangle
                className="alert-icon"
                size={19}
              />

              <div className="alert-info">
                <strong>
                  {process.name} is using{" "}
                  {Number(process.memory_mb).toFixed(2)} MB
                </strong>

                <span>
                  PID: {process.pid} · Review the application
                  manually and close it normally if it is
                  no longer needed.
                </span>
              </div>
            </div>
          ))
        )}

      </section>

    </div>
  );
}


// ===============================
// RCA REPORTS PAGE
// ===============================

function RCAReportsPage() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("ALL");
  const [expandedReport, setExpandedReport] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  async function loadReports(showLoader = false) {
    try {
      if (showLoader) setLoading(true);
      else setRefreshing(true);

      const response = await apiFetch(`/rca/reports?limit=100`);

      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(
          detail.detail || `RCA Reports API returned ${response.status}`
        );
      }

      const data = await response.json();
      setReports(data.reports || []);
      setError("");
      setLastUpdated(new Date());
    } catch (err) {
      setError(`${err.message}. Check that FastAPI is running.`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    loadReports(true);
  }, []);

  const visibleReports = reports.filter((report) => {
    if (filter === "ALL") return true;
    if (filter === "OPEN") return report.incident_status === "OPEN";
    if (filter === "RESOLVED") return report.incident_status === "RESOLVED";
    return report.severity === filter;
  });

  const incidentCount = new Set(
    reports.map((report) => report.incident_id)
  ).size;

  const openIncidentCount = new Set(
    reports
      .filter((report) => report.incident_status === "OPEN")
      .map((report) => report.incident_id)
  ).size;

  function getEvidence(report) {
    // New API responses include parsed `evidence`; older records may
    // have a different JSON structure, so retain safe fallbacks.
    if (report.evidence && typeof report.evidence === "object") {
      return report.evidence;
    }

    try {
      return report.evidence_json
        ? JSON.parse(report.evidence_json)
        : {};
    } catch {
      return {};
    }
  }

  function getConfidence(report, evidence) {
    return evidence.confidence_label ||
      (report.confidence >= 0.65
        ? "HIGH"
        : report.confidence >= 0.4
          ? "MEDIUM"
          : "LOW");
  }

  function formatDate(value) {
    if (!value) return "--";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleString();
  }

  return (
    <div className="rca-page">
      <style>{`
        .rca-stats {
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 16px;
          margin-bottom: 20px;
        }
        .rca-stat-value {
          color: #e8eef8;
          font-size: 28px;
          font-weight: 800;
          margin-top: 12px;
        }
        .rca-report-list {
          display: grid;
          gap: 16px;
        }
        .rca-report-card {
          border: 1px solid #34445e;
          background: #111c2d;
          border-radius: 12px;
          padding: 18px;
        }
        .rca-report-head {
          display: flex;
          align-items: flex-start;
          justify-content: space-between;
          gap: 14px;
          flex-wrap: wrap;
        }
        .rca-report-title {
          color: #e8eef8;
          font-size: 15px;
          font-weight: 750;
        }
        .rca-report-meta {
          color: #91a1b8;
          font-size: 11px;
          margin-top: 7px;
          line-height: 1.6;
        }
        .rca-badges {
          display: flex;
          gap: 7px;
          flex-wrap: wrap;
        }
        .rca-badge {
          display: inline-block;
          border-radius: 6px;
          padding: 5px 9px;
          font-size: 10px;
          font-weight: 800;
          background: #26364d;
          color: #b8c8df;
        }
        .rca-badge.warning {
          background: #473321;
          color: #f6c17e;
        }
        .rca-badge.critical {
          background: #482326;
          color: #ff9999;
        }
        .rca-badge.open {
          background: #473321;
          color: #f6c17e;
        }
        .rca-badge.resolved {
          background: #173d35;
          color: #75dfb8;
        }
        .rca-section {
          margin-top: 16px;
        }
        .rca-section h4 {
          color: #a9bdd8;
          font-size: 11px;
          text-transform: uppercase;
          letter-spacing: .5px;
          margin: 0 0 8px;
        }
        .rca-section p {
          color: #dce6f5;
          font-size: 13px;
          line-height: 1.65;
          margin: 0;
        }
        .rca-list {
          margin: 0;
          padding-left: 19px;
          color: #cbd5e1;
          font-size: 12px;
          line-height: 1.8;
        }
        .rca-report-actions {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          flex-wrap: wrap;
          margin-top: 16px;
          padding-top: 13px;
          border-top: 1px solid #29364a;
        }
        .rca-expand-button {
          background: #1e3a68;
          border: 1px solid #4b83d5;
          color: #a9cbff;
          border-radius: 7px;
          padding: 8px 12px;
          cursor: pointer;
          font-size: 11px;
          font-weight: 700;
        }
        .rca-confidence {
          color: #a9bdd8;
          font-size: 11px;
        }
        .rca-filter-row {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 16px;
        }
        .rca-filter-button {
          background: #17243a;
          border: 1px solid #34445e;
          color: #aab7ca;
          border-radius: 8px;
          padding: 9px 13px;
          cursor: pointer;
          font-size: 11px;
        }
        .rca-filter-button.active {
          background: #1e3a68;
          border-color: #4b83d5;
          color: #8bb9ff;
        }
        .rca-empty {
          color: #91a1b8;
          text-align: center;
          padding: 30px 15px;
          font-size: 13px;
        }
        .rca-error {
          display: flex;
          align-items: center;
          gap: 9px;
          padding: 12px 14px;
          border-radius: 8px;
          background: #482326;
          color: #ffb0b0;
          margin-bottom: 16px;
          font-size: 12px;
        }
        @media (max-width: 750px) {
          .rca-stats { grid-template-columns: 1fr; }
          .rca-report-card { padding: 14px; }
        }
      `}</style>

      <header className="topbar">
        <div>
          <h2>Root Cause Analysis</h2>
          <p>Incident investigations, supporting evidence and recommendations</p>
        </div>
        <button
          className="refresh-button"
          onClick={() => loadReports(false)}
          disabled={refreshing}
        >
          <RefreshCw size={16} />
          {refreshing ? "Refreshing..." : "Refresh Reports"}
        </button>
      </header>

      {error && (
        <div className="rca-error">
          <AlertTriangle size={18} />
          {error}
        </div>
      )}

      <section className="rca-stats">
        <div className="metric-card">
          <div className="metric-heading">
            <span>Total RCA Reports</span>
            <FileText size={20} />
          </div>
          <div className="rca-stat-value">{reports.length}</div>
          <div className="metric-subtitle">Saved analysis records</div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Incidents Analyzed</span>
            <Activity size={20} />
          </div>
          <div className="rca-stat-value">{incidentCount}</div>
          <div className="metric-subtitle">Unique incident records</div>
        </div>

        <div className="metric-card">
          <div className="metric-heading">
            <span>Open Incidents</span>
            <AlertTriangle size={20} />
          </div>
          <div className="rca-stat-value">{openIncidentCount}</div>
          <div className="metric-subtitle">Currently unresolved</div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>RCA Report History</h3>
            <p>
              {lastUpdated
                ? `Last updated ${lastUpdated.toLocaleTimeString()}`
                : "Reports loaded from the SmartOps database"}
            </p>
          </div>
          <History size={20} />
        </div>

        <div className="rca-filter-row">
          {["ALL", "OPEN", "RESOLVED", "WARNING", "CRITICAL"].map((item) => (
            <button
              key={item}
              className={`rca-filter-button ${filter === item ? "active" : ""}`}
              onClick={() => setFilter(item)}
            >
              {item === "ALL" ? "All Reports" : item}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="rca-empty">Loading RCA reports...</div>
        ) : visibleReports.length === 0 ? (
          <div className="rca-empty">
            No RCA reports found for this filter.
          </div>
        ) : (
          <div className="rca-report-list">
            {visibleReports.map((report) => {
              const evidence = getEvidence(report);
              const confidence = getConfidence(report, evidence);
              const expanded = expandedReport === report.id;

              const evidenceItems = Array.isArray(evidence.evidence)
                ? evidence.evidence
                : evidence.evidence
                  ? [evidence.evidence]
                  : [];

              const limitations = Array.isArray(evidence.limitations)
                ? evidence.limitations
                : evidence.limitations
                  ? [evidence.limitations]
                  : [];

              const recommendations = Array.isArray(evidence.recommendations)
                ? evidence.recommendations
                : evidence.recommendations
                  ? [evidence.recommendations]
                  : [];

              return (
                <article className="rca-report-card" key={report.id}>
                  <div className="rca-report-head">
                    <div>
                      <div className="rca-report-title">
                        RCA Report #{report.id} · {report.resource || "Resource"}
                      </div>
                      <div className="rca-report-meta">
                        Incident #{report.incident_id} · {report.incident_key || "Incident"}
                        <br />
                        Created: {formatDate(report.created_at)}
                      </div>
                    </div>

                    <div className="rca-badges">
                      <span className={`rca-badge ${(report.severity || "").toLowerCase()}`}>
                        {report.severity || "UNKNOWN"}
                      </span>
                      <span className={`rca-badge ${(report.incident_status || "").toLowerCase()}`}>
                        {report.incident_status || "UNKNOWN"}
                      </span>
                    </div>
                  </div>

                  <div className="rca-section">
                    <h4>Probable Cause</h4>
                    <p>{report.probable_cause || "Not provided"}</p>
                  </div>

                  <div className="rca-section">
                    <h4>Explanation</h4>
                    <p>{report.explanation || "No separate explanation was recorded for this report."}</p>
                  </div>

                  <div className="rca-report-actions">
                    <span className="rca-confidence">
                      Confidence: <strong>{confidence}</strong>
                      {typeof report.confidence === "number"
                        ? ` · ${Math.round(report.confidence * 100)}% qualitative score`
                        : ""}
                    </span>
                    <button
                      className="rca-expand-button"
                      onClick={() => setExpandedReport(expanded ? null : report.id)}
                    >
                      {expanded ? "Hide details" : "View evidence & recommendations"}
                    </button>
                  </div>

                  {expanded && (
                    <div>
                      <div className="rca-section">
                        <h4>Evidence</h4>
                        {evidenceItems.length ? (
                          <ul className="rca-list">
                            {evidenceItems.map((item, index) => (
                              <li key={index}>{item}</li>
                            ))}
                          </ul>
                        ) : (
                          <p>No evidence recorded.</p>
                        )}
                      </div>

                      <div className="rca-section">
                        <h4>Limitations</h4>
                        {limitations.length ? (
                          <ul className="rca-list">
                            {limitations.map((item, index) => (
                              <li key={index}>{item}</li>
                            ))}
                          </ul>
                        ) : (
                          <p>No limitations recorded in this report.</p>
                        )}
                      </div>

                      <div className="rca-section">
                        <h4>Recommendations</h4>
                        {recommendations.length ? (
                          <ul className="rca-list">
                            {recommendations.map((item, index) => (
                              <li key={index}>{item}</li>
                            ))}
                          </ul>
                        ) : (
                          <p>No recommendations recorded.</p>
                        )}
                      </div>

                      {evidence.confidence_score_note && (
                        <div className="rca-section">
                          <h4>Confidence note</h4>
                          <p>{evidence.confidence_score_note}</p>
                        </div>
                      )}

                      <div className="recovery-safe-note" style={{ marginTop: 16 }}>
                        <ShieldCheck size={16} />
                        RCA is analysis-only. No process was terminated and no recovery action was executed.
                      </div>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}


// ===============================
// MAIN APP
// ===============================

function App() {

  const [metrics, setMetrics] = useState(null);
  const [history, setHistory] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);
  const [activePage, setActivePage] = useState("overview");

  const [currentUser, setCurrentUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);

  // Restore and validate the saved login session.
  useEffect(() => {
    let mounted = true;

    const handleUnauthorized = () => {
      if (mounted) {
        setCurrentUser(null);
        setAuthChecking(false);
      }
    };

    window.addEventListener("smartops:unauthorized", handleUnauthorized);

    async function restoreSession() {
      if (!getAccessToken()) {
        setAuthChecking(false);
        return;
      }

      try {
        const response = await apiFetch("/auth/me");

        if (!response.ok) {
          throw new Error("Session expired");
        }

        const data = await response.json();

        if (mounted) {
          setCurrentUser(data.user || data);
        }
      } catch {
        clearSession();
        if (mounted) setCurrentUser(null);
      } finally {
        if (mounted) setAuthChecking(false);
      }
    }

    restoreSession();

    return () => {
      mounted = false;
      window.removeEventListener(
        "smartops:unauthorized",
        handleUnauthorized
      );
    };
  }, []);

  function handleLogout() {
    clearSession();
    setCurrentUser(null);
    setMetrics(null);
    setHistory([]);
    setAlerts([]);
    setActivePage("overview");
  }


  // Fetch data from FastAPI

  async function loadDashboard() {
    try {

      const [
        metricResponse,
        historyResponse,
        alertResponse
      ] = await Promise.all([

        apiFetch(`/metrics`),
        apiFetch(`/history?limit=20`),
        apiFetch(`/alerts?limit=10&status=ACTIVE`)

      ]);

      if (
        !metricResponse.ok ||
        !historyResponse.ok ||
        !alertResponse.ok
      ) {
        throw new Error("Could not load SmartOps data");
      }

      const metricData = await metricResponse.json();
      const historyData = await historyResponse.json();
      const alertData = await alertResponse.json();

      // Latest server metrics

      if (metricData.hostname) {
        setMetrics(metricData);
      } else {
        setMetrics(null);
      }

      // Historical server metrics

      setHistory(

        (historyData.history || [])
          .slice()
          .reverse()
          .map((item) => ({

            ...item,

            time: new Date(
              item.recorded_at
            ).toLocaleTimeString()

          }))

      );

      // Server alerts

      setAlerts(alertData.alerts || []);

      setError("");
      setLastUpdated(new Date());

    } catch (err) {

      setError(
        err.message + ". Check that FastAPI is running."
      );

    } finally {

      setLoading(false);

    }
  }

  // Automatically refresh every 5 seconds

  useEffect(() => {
    if (!currentUser) return;

    loadDashboard();

    const timer = setInterval(loadDashboard, 5000);

    return () => clearInterval(timer);
  }, [currentUser]);

  const cpu = metrics?.cpu_usage ?? 0;
  const ram = metrics?.ram_usage ?? 0;
  const disk = metrics?.disk_usage ?? 0;

  const healthStatus = !metrics
    ? "Waiting for data"
    : cpu > 80 || ram > 80 || disk > 90
      ? "Needs attention"
      : "Healthy";

  const formatTime = (date) => {
    return date
      ? date.toLocaleTimeString()
      : "--";
  };

  if (authChecking) {
    return (
      <div className="auth-loading">
        Checking SmartOps session...
      </div>
    );
  }

  if (!currentUser) {
    return <Login onLogin={setCurrentUser} />;
  }

  return (

    <div className="app-shell">

      {/* SIDEBAR */}

      <aside className="sidebar">

        <div className="brand">

          <div className="brand-logo">
            <Activity size={25} />
          </div>

          <div>
            <h2>SmartOps</h2>
            <span>INTELLIGENT MONITORING</span>
          </div>

        </div>

        <div className="nav-label">
          WORKSPACE
        </div>

        <button
          className={`nav-item ${
            activePage === "overview" ? "active" : ""
          }`}
          onClick={() => setActivePage("overview")}
        >
          <LayoutDashboard size={19} />
          Overview
        </button>

        <button
          className={`nav-item ${
            activePage === "servers" ? "active" : ""
          }`}
          onClick={() => setActivePage("servers")}
        >
          <Server size={19} />
          Servers
        </button>

        <button
          className={`nav-item ${
            activePage === "alerts" ? "active" : ""
          }`}
          onClick={() => setActivePage("alerts")}
        >
          <Bell size={19} />
          Alerts
        </button>

        <button
          className={`nav-item ${
            activePage === "rca" ? "active" : ""
          }`}
          onClick={() => setActivePage("rca")}
        >
          <FileText size={19} />
          RCA Reports
        </button>

        {currentUser?.role !== "VIEWER" && (
          <button
            className={`nav-item ${
              activePage === "self-healing" ? "active" : ""
            }`}
            onClick={() => setActivePage("self-healing")}
          >
            <ShieldCheck size={19} />
            Self-Healing
          </button>
        )}

        <div className="sidebar-bottom">

          <div className="sidebar-user">
            <div className="sidebar-user-name">
              {currentUser?.username || "User"}
            </div>
            <div className="sidebar-user-role">
              {currentUser?.role || "USER"}
            </div>
          </div>

          <div className="sidebar-connection">
            <div className="connection-dot"></div>
            API Connection
            <span className="online-text">
              {error ? "Offline" : "Connected"}
            </span>
          </div>

          <button type="button" className="sidebar-logout" onClick={handleLogout}>
            <LogOut size={16} />
            Logout
          </button>

        </div>

      </aside>

      {/* MAIN CONTENT */}

      <main className="main-content">

        {activePage === "alerts" ? (

          <AlertHistory />

        ) : activePage === "rca" ? (

          <RCAReportsPage />

        ) : activePage === "self-healing" && currentUser?.role !== "VIEWER" ? (

          <>
            <IntelligencePanel />
            <RecoveryPanel />
          </>

        ) : activePage === "servers" ? (

          <section className="panel">

            <div className="panel-heading">

              <div>
                <h3>Servers</h3>
                <p>Connected server overview</p>
              </div>

              <Server size={20} />

            </div>

            <div className="info-row">
              <span>Hostname</span>

              <strong>
                {metrics?.hostname || "Waiting for monitoring data"}
              </strong>
            </div>

            <div className="info-row">
              <span>Connection</span>

              <strong>
                {error ? "Offline" : "Connected"}
              </strong>
            </div>

            <div className="info-row">
              <span>CPU usage</span>

              <strong>
                {metrics ? `${cpu.toFixed(1)}%` : "--"}
              </strong>
            </div>

            <div className="info-row">
              <span>RAM usage</span>

              <strong>
                {metrics ? `${ram.toFixed(1)}%` : "--"}
              </strong>
            </div>

            <div className="info-row">
              <span>Disk usage</span>

              <strong>
                {metrics ? `${disk.toFixed(1)}%` : "--"}
              </strong>
            </div>

          </section>

        ) : (

          /* OVERVIEW DASHBOARD */

          <>

            <header className="topbar">

              <div>
                <h2>Infrastructure Overview</h2>

                <p>
                  Monitor your server performance and health
                </p>
              </div>

              <button
                className="refresh-button"
                onClick={loadDashboard}
              >
                <RefreshCw size={16} />
                Refresh
              </button>

            </header>

            {/* ERROR MESSAGE */}

            {error && (

              <div className="error-banner">
                <AlertTriangle size={18} />
                {error}
              </div>

            )}

            {/* WELCOME SECTION */}

            <section className="welcome-section">

              <div>

                <div className="eyebrow">
                  SMARTOPS CONTROL CENTER
                </div>

                <h1>Server Monitoring Dashboard</h1>

                <p>
                  Real-time infrastructure insights and
                  intelligent diagnostics.
                </p>

              </div>

              <div className="server-status">
                <span className="status-dot"></span>
                {healthStatus}
              </div>

            </section>

            {/* METRIC CARDS */}

            <section className="overview-grid">

              <MetricCard
                title="CPU Utilization"
                value={metrics ? cpu.toFixed(1) : null}
                icon={Cpu}
                color="blue"
                subtitle="Processor usage"
              />

              <MetricCard
                title="Memory Usage"
                value={metrics ? ram.toFixed(1) : null}
                icon={MemoryStick}
                color="purple"
                subtitle="RAM consumption"
              />

              <MetricCard
                title="Disk Usage"
                value={metrics ? disk.toFixed(1) : null}
                icon={HardDrive}
                color="orange"
                subtitle="Storage utilization"
              />

              <div className="metric-card">

                <div className="metric-heading">
                  <span>Server Status</span>

                  <div className="metric-icon green">
                    <ShieldCheck size={21} />
                  </div>
                </div>

                <div className="status-value">
                  {metrics ? healthStatus : "Waiting"}
                </div>

                <div className="metric-subtitle">
                  {metrics?.hostname || "No server connected"}
                </div>

              </div>

            </section>

            {/* PERFORMANCE CHARTS */}

            <section className="charts-grid">

              {/* CPU CHART */}

              <div className="panel">

                <div className="panel-heading">

                  <div>
                    <h3>CPU Performance</h3>
                    <p>Historical CPU utilization</p>
                  </div>

                  <Cpu size={20} />

                </div>

                <div className="chart-area">

                  {history.length > 0 ? (

                    <ResponsiveContainer
                      width="100%"
                      height="100%"
                    >

                      <AreaChart data={history}>

                        <defs>

                          <linearGradient
                            id="cpuGradient"
                            x1="0"
                            y1="0"
                            x2="0"
                            y2="1"
                          >

                            <stop
                              offset="0%"
                              stopColor="#5796ff"
                              stopOpacity={0.35}
                            />

                            <stop
                              offset="100%"
                              stopColor="#5796ff"
                              stopOpacity={0}
                            />

                          </linearGradient>

                        </defs>

                        <CartesianGrid
                          stroke="#273449"
                          strokeDasharray="3 3"
                        />

                        <XAxis
                          dataKey="time"
                          stroke="#8996a9"
                          tick={{ fontSize: 10 }}
                        />

                        <YAxis
                          domain={[0, 100]}
                          stroke="#8996a9"
                        />

                        <Tooltip
                          contentStyle={{
                            background: "#111c2d",
                            border: "1px solid #334155"
                          }}
                        />

                        <Area
                          type="monotone"
                          dataKey="cpu_usage"
                          stroke="#5796ff"
                          fill="url(#cpuGradient)"
                        />

                      </AreaChart>

                    </ResponsiveContainer>

                  ) : (

                    <div className="empty-state">
                      Waiting for monitoring history...
                    </div>

                  )}

                </div>

              </div>

              {/* RAM CHART */}

              <div className="panel">

                <div className="panel-heading">

                  <div>
                    <h3>Memory Performance</h3>
                    <p>Historical RAM utilization</p>
                  </div>

                  <MemoryStick size={20} />

                </div>

                <div className="chart-area">

                  {history.length > 0 ? (

                    <ResponsiveContainer
                      width="100%"
                      height="100%"
                    >

                      <LineChart data={history}>

                        <CartesianGrid
                          stroke="#273449"
                          strokeDasharray="3 3"
                        />

                        <XAxis
                          dataKey="time"
                          stroke="#8996a9"
                          tick={{ fontSize: 10 }}
                        />

                        <YAxis
                          domain={[0, 100]}
                          stroke="#8996a9"
                        />

                        <Tooltip
                          contentStyle={{
                            background: "#111c2d",
                            border: "1px solid #334155"
                          }}
                        />

                        <Line
                          type="monotone"
                          dataKey="ram_usage"
                          stroke="#a78bfa"
                          strokeWidth={3}
                          dot={false}
                        />

                      </LineChart>

                    </ResponsiveContainer>

                  ) : (

                    <div className="empty-state">
                      Waiting for monitoring history...
                    </div>

                  )}

                </div>

              </div>

            </section>

            {/* ALERTS AND SYSTEM INFORMATION */}

            <section className="bottom-grid">

              {/* RECENT ALERTS */}

              <div className="panel">

                <div className="panel-heading">

                  <div>
                    <h3>Recent Alerts</h3>
                    <p>Latest detected server problems</p>
                  </div>

                  <Bell size={20} />

                </div>

                {alerts.length > 0 ? (

                  alerts.map((alert) => (

                    <div
                      className="alert-row"
                      key={alert.id}
                    >

                      <AlertTriangle
                        size={19}
                        className="alert-icon"
                      />

                      <div className="alert-info">

                        <strong>{alert.message}</strong>

                        <span>
                          {alert.alert_type} · {alert.severity}
                        </span>

                        <span>
                          {formatTime(
                            new Date(alert.created_at)
                          )}
                        </span>

                      </div>

                    </div>

                  ))

                ) : (

                  <div className="empty-state">
                    No active alerts. All systems normal.
                  </div>

                )}

              </div>

              {/* SYSTEM INFORMATION */}

              <div className="panel">

                <div className="panel-heading">

                  <div>
                    <h3>System Information</h3>
                    <p>Connected server details</p>
                  </div>

                  <Server size={20} />

                </div>

                <div className="info-row">
                  <span>Hostname</span>
                  <strong>{metrics?.hostname || "--"}</strong>
                </div>

                <div className="info-row">
                  <span>Operating System</span>
                  <strong>
                    {metrics?.operating_system || "Windows"}
                  </strong>
                </div>

                <div className="info-row">
                  <span>Monitoring records</span>
                  <strong>{history.length}</strong>
                </div>

                <div className="info-row">
                  <span>Last updated</span>
                  <strong>{formatTime(lastUpdated)}</strong>
                </div>

                <div className="info-row">
                  <span>Refresh interval</span>
                  <strong>5 seconds</strong>
                </div>

              </div>

            </section>

            {/* FOOTER */}

            <footer className="footer">

              <span>
                <Zap size={14} />
                SMARTOPS PLATFORM
              </span>

              <span>
                {loading
                  ? "Loading..."
                  : "Monitoring dashboard active"}
              </span>

            </footer>

          </>

        )}

      </main>

    </div>

  );
}

export default App;
