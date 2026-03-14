import { useState, useEffect } from "react";
import { api } from "../api.ts";

const card = {
  background: "#1a1a2e",
  borderRadius: "8px",
  padding: "16px",
  marginBottom: "12px",
  border: "1px solid #2a2a3e",
};

const statusColors: Record<string, string> = {
  proposed: "#f59e0b",
  accepted: "#22c55e",
  contested: "#ef4444",
  superseded: "#6b7280",
  orphaned: "#6b7280",
};

export default function Decisions({ projectId }: { projectId: string }) {
  const [decisions, setDecisions] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [thread, setThread] = useState<any[]>([]);

  useEffect(() => {
    api.listDecisions(projectId).then(setDecisions).catch(() => {});
  }, [projectId]);

  const selectDecision = async (id: string) => {
    const detail = await api.getDecision(id);
    setSelected(detail.decision);
    setThread(detail.discussion);
  };

  const resolve = async (status: string) => {
    if (!selected) return;
    await api.resolveDecision(selected.id, {
      status,
      resolved_by: "human-dashboard",
    });
    const updated = await api.listDecisions(projectId);
    setDecisions(updated);
    setSelected(null);
    setThread([]);
  };

  return (
    <div style={{ display: "flex", gap: "24px" }}>
      <div style={{ flex: 1 }}>
        <h2 style={{ margin: "0 0 16px", color: "#e0e0ff" }}>
          Architectural Decisions
        </h2>
        {decisions.length === 0 && (
          <p style={{ color: "#888" }}>No active decisions.</p>
        )}
        {decisions.map((d) => (
          <div
            key={d.id}
            style={{
              ...card,
              cursor: "pointer",
              borderLeft: `3px solid ${statusColors[d.status] || "#6b7280"}`,
              background: selected?.id === d.id ? "#222244" : "#1a1a2e",
            }}
            onClick={() => selectDecision(d.id)}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ fontWeight: 600 }}>{d.category}</span>
              <span
                style={{
                  padding: "2px 8px", borderRadius: "12px", fontSize: "11px",
                  fontWeight: 600, background: statusColors[d.status], color: "#fff",
                }}
              >
                {d.status}
              </span>
            </div>
            <div style={{ fontSize: "14px", marginTop: "4px" }}>
              {d.decision}
            </div>
            <div style={{ fontSize: "12px", color: "#888", marginTop: "4px" }}>
              by {d.agent_id} | {new Date(d.created_at).toLocaleString()}
            </div>
          </div>
        ))}
      </div>

      {selected && (
        <div style={{ flex: 1 }}>
          <h3 style={{ color: "#e0e0ff" }}>Decision Detail</h3>
          <div style={card}>
            <div><strong>Category:</strong> {selected.category}</div>
            <div style={{ marginTop: "8px" }}><strong>Decision:</strong> {selected.decision}</div>
            <div style={{ marginTop: "8px" }}><strong>Rationale:</strong> {selected.rationale}</div>
            <div style={{ marginTop: "8px", color: "#888", fontSize: "13px" }}>
              Agent: {selected.agent_id} | Status: {selected.status}
            </div>
            {selected.affects?.length > 0 && (
              <div style={{ marginTop: "8px", fontSize: "13px" }}>
                <strong>Affects:</strong> {selected.affects.join(", ")}
              </div>
            )}
          </div>

          {thread.length > 0 && (
            <>
              <h4 style={{ color: "#e0e0ff" }}>Discussion Thread</h4>
              {thread.map((e: any) => (
                <div
                  key={e.id}
                  style={{
                    ...card,
                    borderLeft: `3px solid ${
                      e.position === "align" ? "#22c55e" :
                      e.position === "counter" ? "#ef4444" :
                      e.position === "question" ? "#06b6d4" : "#6b7280"
                    }`,
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ fontWeight: 600, textTransform: "uppercase", fontSize: "12px" }}>
                      {e.position}
                    </span>
                    <span style={{ fontSize: "12px", color: "#888" }}>{e.agent_id}</span>
                  </div>
                  <div style={{ marginTop: "4px", fontSize: "14px" }}>{e.message}</div>
                  {e.proposed_alternative && (
                    <div style={{ marginTop: "4px", fontSize: "13px", color: "#f59e0b" }}>
                      Alternative: {e.proposed_alternative}
                    </div>
                  )}
                </div>
              ))}
            </>
          )}

          {selected.status === "contested" && (
            <div style={{ display: "flex", gap: "8px", marginTop: "12px" }}>
              <button
                onClick={() => resolve("accepted")}
                style={{
                  background: "#22c55e", color: "#fff", border: "none",
                  padding: "8px 16px", borderRadius: "4px", cursor: "pointer",
                }}
              >
                Accept Original
              </button>
              <button
                onClick={() => resolve("superseded")}
                style={{
                  background: "#f59e0b", color: "#fff", border: "none",
                  padding: "8px 16px", borderRadius: "4px", cursor: "pointer",
                }}
              >
                Supersede (Accept Alternative)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
