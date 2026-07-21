import React, { useState } from "react";
import { Link } from "react-router-dom";

export default function DashboardApp() {
  const [turnCount, setTurnCount] = useState<number | null>(null);
  const [budgetWarning, setBudgetWarning] = useState(false);
  const [providers, setProviders] = useState<string[]>(["qwen", "deepseek"]);

  return (
    <div role="main" aria-label="QPP Dashboard v1.8 Multi-Brain" style={{ fontFamily: "system-ui, sans-serif", padding: "1.5rem", maxWidth: "960px", margin: "0 auto", color: "#111", background: "#fff", minHeight: "100vh" }}>
      <header style={{ borderBottom: "2px solid #e5e7eb", paddingBottom: "1rem", marginBottom: "1.5rem" }}>
        <h1 style={{ fontSize: "1.75rem", margin: 0, color: "#1a1a1a" }}>QPP Dashboard v1.8 — Qwen + DeepSeek</h1>
        <nav aria-label="Primary navigation" style={{ marginTop: "0.75rem", display: "flex", gap: "1rem", flexWrap: "wrap" }}>
          <Link to="/" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Go to runs list">Runs</Link>
          <Link to="/memory" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Memory inspector">Memory</Link>
          <Link to="/skills" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Skills list">Skills</Link>
          <Link to="/approvals" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Approval center">Approvals</Link>
          <Link to="/settings" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Settings">Settings</Link>
          <Link to="/doctor" style={{ color: "#2563eb", textDecoration: "none", fontWeight: 600 }} aria-label="Doctor status">Doctor</Link>
        </nav>
      </header>

      <section aria-label="Status summary" style={{ display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1.5rem" }}>
        <div style={{ padding: "1rem", border: "1px solid #e5e7eb", borderRadius: "8px", flex: 1, minWidth: "200px" }} aria-live="polite">
          <h2 style={{ margin: "0 0 0.5rem", fontSize: "1rem", color: "#374151" }}>Turn Counter</h2>
          <p style={{ margin: 0, fontSize: "1.25rem", fontWeight: 700, color: "#111" }}>{turnCount !== null ? turnCount : "—"}</p>
        </div>
        <div style={{ padding: "1rem", border: budgetWarning ? "2px solid #f59e0b" : "1px solid #e5e7eb", borderRadius: "8px", flex: 1, minWidth: "200px" }} aria-live="polite">
          <h2 style={{ margin: "0 0 0.5rem", fontSize: "1rem", color: "#374151" }}>Budget Warning</h2>
          <p style={{ margin: 0, fontWeight: 600, color: budgetWarning ? "#b45309" : "#374151" }}>
            {budgetWarning ? "At 80% — review usage." : "Within budget."}
          </p>
        </div>
      </section>

      <section aria-label="Quick actions">
        <h2 style={{ fontSize: "1.125rem", marginBottom: "0.75rem", color: "#1a1a1a" }}>Quick Actions</h2>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <Link to="/runs/new" style={{ padding: "0.5rem 1rem", background: "#111", color: "#fff", borderRadius: "6px", textDecoration: "none", fontWeight: 600 }} aria-label="Start a new run">Start Run</Link>
          <Link to="/approvals" style={{ padding: "0.5rem 1rem", background: "#e5e7eb", color: "#111", borderRadius: "6px", textDecoration: "none", fontWeight: 600 }} aria-label="View pending approvals">Pending Approvals</Link>
          <Link to="/doctor" style={{ padding: "0.5rem 1rem", background: "#e5e7eb", color: "#111", borderRadius: "6px", textDecoration: "none", fontWeight: 600 }} aria-label="Run doctor diagnostics">Doctor</Link>
        </div>
      </section>

      <section aria-label="Providers" style={{ marginTop: "1.5rem", padding: "1rem", background: "#f5f3ff", border: "1px solid #8b5cf6", borderRadius: "8px" }}>
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem", color: "#4c1d95" }}>Supported Brain Providers (v1.8)</h2>
        <ul style={{ margin: 0, paddingLeft: "1.25rem", color: "#4c1d95" }}>
          <li><strong>Qwen</strong> — chat.qwen.ai (default, backward compat)</li>
          <li><strong>DeepSeek</strong> — chat.deepseek.com + www variant, DeepThink R1 with &lt;think&gt; stripping</li>
          <li>Provider detection via URL origin, explicit override when auto_detect false</li>
          <li>Provider-mismatch guard: one run / one bound tab + provider, explicit rebind consent required</li>
        </ul>
      </section>

      <section aria-label="Error recovery" style={{ marginTop: "2rem", padding: "1rem", background: "#fff7ed", border: "1px solid #fbbf24", borderRadius: "8px" }}>
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem", color: "#b45309" }}>Recovery Hints</h2>
        <ul style={{ margin: 0, paddingLeft: "1.25rem", color: "#92400e" }}>
          <li>Sandbox unavailable: Check Docker/Podman installation.</li>
          <li>Approval denied: Review approval request; edit args if needed.</li>
          <li>Loop guard tripped: Same args or error occurred repeatedly.</li>
          <li>Policy denied: Hard deny list triggered; review policy config.</li>
          <li>Provider mismatch: Run bound to different provider (Qwen vs DeepSeek). Rebind with consent or start new run.</li>
          <li>DOM broken: Selectors may have changed. Run Doctor check: window.qppDoctor() in console.</li>
          <li>DeepSeek server busy: High traffic / rate limit. Wider auto-send jitter applied; manual relay fallback.</li>
        </ul>
      </section>

      <section aria-label="Accessibility notes" style={{ marginTop: "2rem", padding: "1rem", background: "#f0fdf4", border: "1px solid #22c55e", borderRadius: "8px" }}>
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem", color: "#166534" }}>Accessibility & UX</h2>
        <p style={{ margin: 0, color: "#166534" }}>
          All buttons include labels. Focus order follows visual order. Contrast meets WCAG AA. Disabled buttons include explanation text (not hidden).
        </p>
      </section>
    </div>
  );
}
