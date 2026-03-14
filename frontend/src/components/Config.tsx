import { useState, useEffect } from "react";
import { api } from "../api.ts";

const card = {
  background: "#1a1a2e",
  borderRadius: "8px",
  padding: "16px",
  marginBottom: "12px",
  border: "1px solid #2a2a3e",
};

const inputStyle = {
  background: "#0d0d1a",
  color: "#e0e0e0",
  border: "1px solid #2a2a3e",
  padding: "8px 12px",
  borderRadius: "4px",
  fontSize: "14px",
  width: "100%",
};

export default function Config({ projectId }: { projectId: string }) {
  const [projects, setProjects] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [repoUrl, setRepoUrl] = useState("");

  useEffect(() => {
    api.listProjects().then(setProjects).catch(() => {});
  }, []);

  const createProject = async () => {
    if (!name.trim()) return;
    await api.createProject({ name, repo_url: repoUrl || null });
    setName("");
    setRepoUrl("");
    const updated = await api.listProjects();
    setProjects(updated);
  };

  return (
    <div>
      <h2 style={{ margin: "0 0 16px", color: "#e0e0ff" }}>
        Project Configuration
      </h2>

      <div style={card}>
        <h3 style={{ margin: "0 0 12px", fontSize: "16px", color: "#e0e0ff" }}>
          Register New Project
        </h3>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <input
            style={inputStyle}
            placeholder="Project name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <input
            style={inputStyle}
            placeholder="Repository URL (optional)"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
          />
          <button
            onClick={createProject}
            style={{
              background: "#6c63ff", color: "#fff", border: "none",
              padding: "8px 16px", borderRadius: "4px", cursor: "pointer",
              alignSelf: "flex-start",
            }}
          >
            Create Project
          </button>
        </div>
      </div>

      <h3 style={{ color: "#e0e0ff", marginTop: "24px" }}>
        Registered Projects
      </h3>

      {projects.length === 0 && (
        <p style={{ color: "#888" }}>No projects registered yet.</p>
      )}

      {projects.map((p) => (
        <div key={p.id} style={card}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <strong>{p.name}</strong>
            <span style={{ fontSize: "12px", color: "#888" }}>{p.id}</span>
          </div>
          {p.repo_url && (
            <div style={{ fontSize: "13px", color: "#888", marginTop: "4px" }}>
              {p.repo_url}
            </div>
          )}
          <div style={{ fontSize: "12px", color: "#666", marginTop: "8px", display: "flex", gap: "16px" }}>
            <span>TTL: {p.session_ttl_minutes}min</span>
            <span>Escalation: {p.escalation_timeout_minutes}min</span>
            <span>Max rounds: {p.escalation_max_rounds}</span>
            <span>Commits: {p.commit_semantics}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
