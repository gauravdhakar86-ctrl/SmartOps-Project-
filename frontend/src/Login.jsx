import { useState } from "react";
import { Activity, Lock, User, Eye, EyeOff } from "lucide-react";
import { apiFetch, saveSession } from "./api";

export default function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();

    setLoading(true);
    setError("");

    try {
      const response = await apiFetch("/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          username: username.trim(),
          password
        })
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          data.detail || `Login failed (${response.status})`
        );
      }

      saveSession(data);
      setPassword("");
      onLogin(data.user);

    } catch (err) {
      setError(err.message || "Unable to connect to SmartOps server.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">

        <div className="login-brand-icon">
          <Activity size={32} />
        </div>

        <h1>SmartOps</h1>
        <p className="login-subtitle">
          INTELLIGENT SERVER MONITORING PLATFORM
        </p>

        <h2>Welcome Back</h2>
        <p className="login-description">
          Sign in to access your monitoring dashboard.
        </p>

        <form onSubmit={handleSubmit}>

          <label>Username</label>
          <div className="login-input-wrapper">
            <User size={18} />
            <input
              type="text"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder="Enter username"
              autoComplete="username"
              required
            />
          </div>

          <label>Password</label>
          <div className="login-input-wrapper">
            <Lock size={18} />
            <input
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter password"
              autoComplete="current-password"
              required
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="login-button"
            disabled={loading}
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>

        </form>

        <p className="login-footer">
          Secure access · SmartOps Platform
        </p>

      </div>
    </div>
  );
}
