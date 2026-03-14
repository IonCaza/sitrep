import { useState, useEffect } from "react";
import Dashboard from "./components/Dashboard.tsx";
import Decisions from "./components/Decisions.tsx";
import Escalations from "./components/Escalations.tsx";
import Config from "./components/Config.tsx";
import { api } from "./api.ts";

type Tab = "dashboard" | "decisions" | "escalations" | "config";

export default function App() {
  const [tab, setTab] = useState<Tab>("dashboard");
  const [projectId, setProjectId] = useState("default");
  const [projects, setProjects] = useState<any[]>([]);

  useEffect(() => {
    api.listProjects().then(setProjects).catch(() => {});
  }, []);

  const navStyle = (t: Tab) => ({
    padding: "8px 16px",
    cursor: "pointer" as const,
    background: tab === t ? "#1a1a2e" : "transparent",
    color: tab === t ? "#e0e0ff" : "#888",
    border: "none",
    borderBottom: tab === t ? "2px solid #6c63ff" : "2px solid transparent",
    fontSize: "14px",
    fontWeight: tab === t ? 600 : 400,
  });

  return (
    <div
      style={{
        fontFamily:
          '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace',
        background: "#0d0d1a",
        color: "#e0e0e0",
        minHeight: "100vh",
      }}
    >
      <header
        style={{
          padding: "16px 24px",
          borderBottom: "1px solid #1a1a2e",
          display: "flex",
          alignItems: "center",
          gap: "24px",
        }}
      >
        <h1 style={{ margin: 0, fontSize: "20px", color: "#6c63ff" }}>
          SITREP
        </h1>
        <nav style={{ display: "flex", gap: "4px" }}>
          <button style={navStyle("dashboard")} onClick={() => setTab("dashboard")}>
            Sessions
          </button>
          <button style={navStyle("decisions")} onClick={() => setTab("decisions")}>
            Decisions
          </button>
          <button style={navStyle("escalations")} onClick={() => setTab("escalations")}>
            Escalations
          </button>
          <button style={navStyle("config")} onClick={() => setTab("config")}>
            Config
          </button>
        </nav>
        <div style={{ marginLeft: "auto", fontSize: "13px" }}>
          <label style={{ color: "#888", marginRight: "8px" }}>Project:</label>
          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            style={{
              background: "#1a1a2e",
              color: "#e0e0e0",
              border: "1px solid #2a2a3e",
              padding: "4px 8px",
              borderRadius: "4px",
            }}
          >
            {projects.length === 0 && <option value="default">default</option>}
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      </header>

      <main style={{ padding: "24px" }}>
        {tab === "dashboard" && <Dashboard projectId={projectId} />}
        {tab === "decisions" && <Decisions projectId={projectId} />}
        {tab === "escalations" && <Escalations projectId={projectId} />}
        {tab === "config" && <Config projectId={projectId} />}
      </main>
    </div>
  );
}
