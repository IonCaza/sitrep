import { useState, useEffect } from "react";
import { api } from "../api.ts";

const card = {
  background: "#1a1a2e",
  borderRadius: "8px",
  padding: "16px",
  marginBottom: "12px",
  border: "1px solid #2a2a3e",
};

export default function Escalations({ projectId }: { projectId: string }) {
  const [escalations, setEscalations] = useState<any[]>([]);
  const [resolving, setResolving] = useState<string | null>(null);
  const [resolution, setResolution] = useState("");

  useEffect(() => {
    api.listEscalations(projectId).then(setEscalations).catch(() => {});
  }, [projectId]);

  const resolve = async (escalationId: string) => {
    if (!resolution.trim()) return;
    await api.resolveEscalation(escalationId, {
      resolution,
      resolved_by: "human-dashboard",
      decision_status: "accepted",
    });
    setResolving(null);
    setResolution("");
    const updated = await api.listEscalations(projectId);
    setEscalations(updated);
  };

  return (
    <div>
      <h2 style={{ margin: "0 0 16px", color: "#e0e0ff" }}>
        Escalation Queue
      </h2>

      {escalations.length === 0 && (
        <div style={{ ...card, textAlign: "center", color: "#888" }}>
          No open escalations. All agent conflicts have been resolved.
        </div>
      )}

      {escalations.map((e) => (
        <div
          key={e.id}
          style={{ ...card, borderLeft: "3px solid #ef4444" }}
        >
          <div style={{ fontWeight: 600 }}>{e.reason}</div>
          <div style={{ fontSize: "12px", color: "#888", marginTop: "8px" }}>
            Decision: {e.decision_id} | Created:{" "}
            {new Date(e.created_at).toLocaleString()}
          </div>

          {resolving === e.id ? (
            <div style={{ marginTop: "12px" }}>
              <textarea
                value={resolution}
                onChange={(ev) => setResolution(ev.target.value)}
                placeholder="Describe your resolution..."
                style={{
                  width: "100%", minHeight: "80px", background: "#0d0d1a",
                  color: "#e0e0e0", border: "1px solid #2a2a3e",
                  borderRadius: "4px", padding: "8px", fontSize: "13px",
                }}
              />
              <div style={{ display: "flex", gap: "8px", marginTop: "8px" }}>
                <button
                  onClick={() => resolve(e.id)}
                  style={{
                    background: "#22c55e", color: "#fff", border: "none",
                    padding: "6px 14px", borderRadius: "4px", cursor: "pointer",
                  }}
                >
                  Resolve
                </button>
                <button
                  onClick={() => { setResolving(null); setResolution(""); }}
                  style={{
                    background: "#2a2a3e", color: "#e0e0e0", border: "none",
                    padding: "6px 14px", borderRadius: "4px", cursor: "pointer",
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button
              onClick={() => setResolving(e.id)}
              style={{
                marginTop: "12px", background: "#6c63ff", color: "#fff",
                border: "none", padding: "6px 14px", borderRadius: "4px",
                cursor: "pointer",
              }}
            >
              Resolve This Escalation
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
