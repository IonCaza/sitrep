import { useState, useEffect } from "react";
import { api } from "../api.ts";

const card = {
  background: "#1a1a2e",
  borderRadius: "8px",
  padding: "16px",
  marginBottom: "12px",
  border: "1px solid #2a2a3e",
};

const badge = (color: string) => ({
  display: "inline-block",
  padding: "2px 8px",
  borderRadius: "12px",
  fontSize: "11px",
  fontWeight: 600,
  background: color,
  color: "#fff",
  marginLeft: "8px",
});

const statusColors: Record<string, string> = {
  active: "#22c55e",
  completed: "#3b82f6",
  expired: "#ef4444",
};

const intentColors: Record<string, string> = {
  feature: "#6c63ff",
  spike: "#f59e0b",
  experiment: "#8b5cf6",
  analysis: "#06b6d4",
  hotfix: "#ef4444",
};

const toggleBtn = (active: boolean) => ({
  padding: "6px 14px",
  cursor: "pointer" as const,
  background: active ? "#2a2a3e" : "transparent",
  color: active ? "#e0e0e0" : "#666",
  border: "1px solid #2a2a3e",
  borderRadius: "4px",
  fontSize: "13px",
});

function formatDuration(start: Date, end: Date): string {
  const ms = end.getTime() - start.getTime();
  const mins = Math.floor(ms / 60000);
  if (mins < 60) return `${mins}m`;
  const hrs = Math.floor(mins / 60);
  return `${hrs}h ${mins % 60}m`;
}

function SessionCard({
  session: s,
  isExpanded,
  onToggle,
}: {
  session: any;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const [detail, setDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  useEffect(() => {
    if (isExpanded && !detail) {
      setLoadingDetail(true);
      api
        .getSession(s.id)
        .then(setDetail)
        .catch(() => {})
        .finally(() => setLoadingDetail(false));
    }
  }, [isExpanded, s.id]);

  return (
    <div
      style={{
        ...card,
        cursor: "pointer",
        transition: "border-color 0.15s",
        borderColor: isExpanded ? "#6c63ff" : "#2a2a3e",
      }}
    >
      <div
        onClick={onToggle}
        onMouseEnter={(e) => {
          if (!isExpanded) e.currentTarget.parentElement!.style.borderColor = "#6c63ff";
        }}
        onMouseLeave={(e) => {
          if (!isExpanded) e.currentTarget.parentElement!.style.borderColor = "#2a2a3e";
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <div>
            <strong>{s.task}</strong>
            <span style={badge(statusColors[s.status] || "#6b7280")}>{s.status}</span>
            {s.branch_intent && (
              <span style={badge(intentColors[s.branch_intent] || "#6b7280")}>
                {s.branch_intent}
              </span>
            )}
          </div>
          <span style={{ color: "#888", fontSize: "12px" }}>{s.agent_id}</span>
        </div>
        {s.branch && (
          <div style={{ fontSize: "13px", color: "#888", marginTop: "4px" }}>
            Branch: <code>{s.branch}</code>
          </div>
        )}
        {!isExpanded && s.summary && (
          <div style={{ fontSize: "12px", color: "#999", marginTop: "6px", fontStyle: "italic" }}>
            {s.summary.length > 150 ? s.summary.slice(0, 150) + "..." : s.summary}
          </div>
        )}
        {s.scope && s.scope.length > 0 && !isExpanded && (
          <div style={{ fontSize: "12px", color: "#666", marginTop: "4px" }}>
            Scope: {s.scope.join(", ")}
          </div>
        )}
        <div style={{ fontSize: "11px", color: "#555", marginTop: "8px" }}>
          {new Date(s.created_at).toLocaleString()}
          {s.completed_at && <> &rarr; {new Date(s.completed_at).toLocaleString()}</>}
          {s.completed_at && s.created_at && (
            <span style={{ marginLeft: "8px", color: "#6c63ff" }}>
              ({formatDuration(new Date(s.created_at), new Date(s.completed_at))})
            </span>
          )}
        </div>
      </div>

      {isExpanded && (
        <div style={{ borderTop: "1px solid #2a2a3e", marginTop: "12px", paddingTop: "12px" }}>
          {loadingDetail && <p style={{ color: "#888", margin: 0 }}>Loading details...</p>}

          {detail && (
            <>
              {s.scope && s.scope.length > 0 && (
                <div style={{ fontSize: "12px", color: "#888", marginBottom: "8px" }}>
                  <strong>Scope:</strong> {s.scope.join(", ")}
                </div>
              )}

              {detail.session.summary && (
                <div
                  style={{
                    background: "#0d0d1a",
                    borderRadius: "6px",
                    padding: "12px",
                    marginBottom: "12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#6c63ff",
                      marginBottom: "4px",
                      textTransform: "uppercase",
                      letterSpacing: "0.5px",
                    }}
                  >
                    Summary
                  </div>
                  <div style={{ fontSize: "13px", color: "#ccc", lineHeight: "1.5" }}>
                    {detail.session.summary}
                  </div>
                </div>
              )}

              {detail.decisions.length > 0 && (
                <div style={{ marginBottom: "12px" }}>
                  <div
                    style={{
                      fontSize: "12px",
                      color: "#6c63ff",
                      marginBottom: "8px",
                      textTransform: "uppercase",
                      letterSpacing: "0.5px",
                    }}
                  >
                    Decisions ({detail.decisions.length})
                  </div>
                  {detail.decisions.map((d: any) => (
                    <div
                      key={d.id}
                      style={{
                        background: "#0d0d1a",
                        borderRadius: "6px",
                        padding: "10px",
                        marginBottom: "6px",
                        borderLeft: "3px solid #6c63ff",
                      }}
                    >
                      <div style={{ fontSize: "13px", color: "#e0e0e0" }}>
                        <span style={{ color: "#888" }}>[{d.category}]</span> {d.decision}
                      </div>
                      <div style={{ fontSize: "12px", color: "#666", marginTop: "4px" }}>
                        {d.rationale}
                      </div>
                      <div style={{ fontSize: "11px", color: "#555", marginTop: "4px" }}>
                        Status: {d.status}
                        {d.affects && d.affects.length > 0 && (
                          <> &middot; Affects: {d.affects.join(", ")}</>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {detail.claims.length > 0 && (
                <div>
                  <div
                    style={{
                      fontSize: "12px",
                      color: "#f59e0b",
                      marginBottom: "8px",
                      textTransform: "uppercase",
                      letterSpacing: "0.5px",
                    }}
                  >
                    Active Claims ({detail.claims.length})
                  </div>
                  {detail.claims.map((c: any) => (
                    <div
                      key={c.id}
                      style={{
                        background: "#0d0d1a",
                        borderRadius: "6px",
                        padding: "10px",
                        marginBottom: "6px",
                        borderLeft: "3px solid #f59e0b",
                      }}
                    >
                      <div style={{ fontSize: "13px", color: "#e0e0e0" }}>
                        {c.files?.join(", ")}
                      </div>
                      <div style={{ fontSize: "12px", color: "#888", marginTop: "4px" }}>
                        {c.intent_summary}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {detail.decisions.length === 0 && detail.claims.length === 0 && !detail.session.summary && (
                <p style={{ color: "#666", margin: 0, fontSize: "13px" }}>
                  No decisions, claims, or summary recorded for this session.
                </p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function Dashboard({ projectId }: { projectId: string }) {
  const [sessions, setSessions] = useState<any[]>([]);
  const [allSessions, setAllSessions] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);
  const [branches, setBranches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showHistory, setShowHistory] = useState(false);
  const [expandedSession, setExpandedSession] = useState<string | null>(null);

  const refresh = () => {
    setLoading(true);
    const fetches: Promise<any>[] = [
      api.listSessions(projectId, true),
      api.listClaims(projectId),
      api.listBranches(projectId),
    ];
    if (showHistory) {
      fetches.push(api.listSessions(projectId, false));
    }
    Promise.all(fetches)
      .then(([s, c, b, all]) => {
        setSessions(s);
        setClaims(c);
        setBranches(b);
        if (all) setAllSessions(all);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(refresh, [projectId, showHistory]);

  useEffect(() => {
    setExpandedSession(null);
  }, [showHistory]);

  const displaySessions = showHistory ? allSessions : sessions;
  const activeSessions = displaySessions.filter((s) => s.status === "active");
  const completedSessions = displaySessions.filter((s) => s.status === "completed");
  const expiredSessions = displaySessions.filter((s) => s.status === "expired");

  const toggleSession = (id: string) => {
    setExpandedSession((prev) => (prev === id ? null : id));
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "20px",
        }}
      >
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <h2 style={{ margin: 0, color: "#e0e0ff" }}>Sessions</h2>
          <button style={toggleBtn(!showHistory)} onClick={() => setShowHistory(false)}>
            Active
          </button>
          <button style={toggleBtn(showHistory)} onClick={() => setShowHistory(true)}>
            All
          </button>
        </div>
        <button
          onClick={refresh}
          style={{
            background: "#2a2a3e",
            color: "#e0e0e0",
            border: "none",
            padding: "6px 14px",
            borderRadius: "4px",
            cursor: "pointer",
            fontSize: "13px",
          }}
        >
          Refresh
        </button>
      </div>

      {loading && <p style={{ color: "#888" }}>Loading...</p>}

      {displaySessions.length === 0 && !loading && (
        <p style={{ color: "#888" }}>No sessions found.</p>
      )}

      {activeSessions.length > 0 && (
        <>
          {showHistory && (
            <h3
              style={{
                color: "#22c55e",
                fontSize: "13px",
                textTransform: "uppercase",
                letterSpacing: "0.5px",
                marginBottom: "8px",
              }}
            >
              Active ({activeSessions.length})
            </h3>
          )}
          {activeSessions.map((s) => (
            <SessionCard
              key={s.id}
              session={s}
              isExpanded={expandedSession === s.id}
              onToggle={() => toggleSession(s.id)}
            />
          ))}
        </>
      )}

      {showHistory && completedSessions.length > 0 && (
        <>
          <h3
            style={{
              color: "#3b82f6",
              fontSize: "13px",
              textTransform: "uppercase",
              letterSpacing: "0.5px",
              marginTop: "24px",
              marginBottom: "8px",
            }}
          >
            Completed ({completedSessions.length})
          </h3>
          {completedSessions.map((s) => (
            <SessionCard
              key={s.id}
              session={s}
              isExpanded={expandedSession === s.id}
              onToggle={() => toggleSession(s.id)}
            />
          ))}
        </>
      )}

      {showHistory && expiredSessions.length > 0 && (
        <>
          <h3
            style={{
              color: "#ef4444",
              fontSize: "13px",
              textTransform: "uppercase",
              letterSpacing: "0.5px",
              marginTop: "24px",
              marginBottom: "8px",
            }}
          >
            Expired ({expiredSessions.length})
          </h3>
          {expiredSessions.map((s) => (
            <SessionCard
              key={s.id}
              session={s}
              isExpanded={expandedSession === s.id}
              onToggle={() => toggleSession(s.id)}
            />
          ))}
        </>
      )}

      <h3 style={{ color: "#e0e0ff", marginTop: "32px" }}>Active Claims</h3>
      {claims.length === 0 && <p style={{ color: "#888" }}>No active claims.</p>}
      {claims.map((c) => (
        <div key={c.id} style={{ ...card, borderLeft: "3px solid #f59e0b" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <strong style={{ fontSize: "13px" }}>{c.files?.join(", ")}</strong>
            <span style={badge(c.claim_type === "exclusive" ? "#ef4444" : "#22c55e")}>
              {c.claim_type}
            </span>
          </div>
          <div style={{ fontSize: "13px", color: "#aaa", marginTop: "4px" }}>
            {c.intent_summary}
          </div>
          <div style={{ fontSize: "12px", color: "#666", marginTop: "4px" }}>
            Agent: {c.agent_id} | Risk: {c.risk_if_concurrent}
          </div>
        </div>
      ))}

      <h3 style={{ color: "#e0e0ff", marginTop: "32px" }}>Branches</h3>
      {branches.length === 0 && <p style={{ color: "#888" }}>No tracked branches.</p>}
      {branches.map((b) => (
        <div key={b.id} style={card}>
          <code>{b.branch_name}</code>
          <span style={badge(intentColors[b.intent] || "#6b7280")}>{b.intent}</span>
          {b.commits_ahead > 0 && (
            <span style={{ color: "#888", fontSize: "12px", marginLeft: "12px" }}>
              {b.commits_ahead} commits ahead
            </span>
          )}
        </div>
      ))}
    </div>
  );
}
