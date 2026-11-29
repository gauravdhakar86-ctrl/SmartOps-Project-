

import { useEffect, useState } from "react";
import { apiFetch } from "./api";
import {
  Bell,
  RefreshCw,
  AlertTriangle,
  CheckCircle,
  Clock,
  History
} from "lucide-react";

const API = "http://127.0.0.1:8000";

function AlertHistory() {
  const [filter, setFilter] = useState("ALL");
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadAlerts() {
    try {
      setLoading(true);

      const response = await apiFetch(`/alerts?status=${filter}&limit=100`);

      if (!response.ok) {
        throw new Error("Unable to load alert history");
      }

      const data = await response.json();

      setAlerts(data.alerts || []);
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAlerts();

    const timer = setInterval(loadAlerts, 5000);

    return () => clearInterval(timer);
  }, [filter]);

  function formatDate(value) {
    if (!value) return "--";

    return new Date(value).toLocaleString();
  }

  const activeCount = alerts.filter(
    (alert) => alert.status === "ACTIVE"
  ).length;

  const resolvedCount = alerts.filter(
    (alert) => alert.status === "RESOLVED"
  ).length;

  return (
    <div className="history-page">

      <div className="topbar">
        <div>
          <h2>Alert Management</h2>
          <p>Monitor and review server incidents</p>
        </div>

        <button
          className="refresh-button"
          onClick={loadAlerts}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <section className="history-stats">

        <div className="metric-card">
          <Bell />
          <h3>Active Alerts</h3>
          <h2>{activeCount}</h2>
        </div>

        <div className="metric-card">
          <CheckCircle />
          <h3>Resolved Alerts</h3>
          <h2>{resolvedCount}</h2>
        </div>

        <div className="metric-card">
          <History />
          <h3>Total Displayed</h3>
          <h2>{alerts.length}</h2>
        </div>

      </section>

      <section className="panel history-panel">

        <div className="panel-heading">
          <div>
            <h3>Alert History</h3>
            <p>All recorded server incidents</p>
          </div>

          <Clock size={20} />
        </div>

        <div className="history-filters">

          {["ACTIVE", "RESOLVED", "ALL"].map((item) => (
            <button
              key={item}
              className={
                filter === item
                  ? "history-filter active"
                  : "history-filter"
              }
              onClick={() => setFilter(item)}
            >
              {item === "ALL" ? "All Alerts" : item}
            </button>
          ))}

        </div>

        {error && (
          <div className="error-banner">
            {error}
          </div>
        )}

        {loading ? (
          <div className="empty-state">
            Loading alert history...
          </div>
        ) : alerts.length === 0 ? (
          <div className="empty-state">
            No alerts found in this category.
          </div>
        ) : (

          <div className="history-table-wrapper">

            <table className="history-table">

              <thead>
                <tr>
                  <th>ID</th>
                  <th>Problem</th>
                  <th>Severity</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Resolved</th>
                </tr>
              </thead>

              <tbody>

                {alerts.map((alert) => (

                  <tr key={alert.id}>

                    <td>#{alert.id}</td>

                    <td>
                      <strong>{alert.alert_type}</strong>
                      <small>{alert.message}</small>
                    </td>

                    <td>
                      <span className={
                        `severity-badge ${alert.severity.toLowerCase()}`
                      }>
                        {alert.severity}
                      </span>
                    </td>

                    <td>
                      <span className={
                        `status-badge ${alert.status.toLowerCase()}`
                      }>
                        {alert.status}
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

export default AlertHistory;
