import React, { useState } from "react";
import { Link } from "react-router-dom";

export default function DashboardApp() {
  const [turnCount, setTurnCount] = useState<number | null>(null);
  const [budgetWarning, setBudgetWarning] = useState(false);
  const [providers] = useState<string[]>(["qwen", "deepseek"]);

  return (
    <div
      role="main"
      aria-label="QPP Dashboard v2.0 Smart Orchestration"
      style={{
        fontFamily: "system-ui, -apple-system, sans-serif",
        padding: "2rem",
        maxWidth: "1000px",
        margin: "0 auto",
        color: "#e0e0e8",
        background: "linear-gradient(180deg, #0b0c14 0%, #0f1019 100%)",
        minHeight: "100vh",
      }}
    >
      {/* Hero Header */}
      <header
        style={{
          borderBottom: "1px solid #232536",
          paddingBottom: "1.5rem",
          marginBottom: "2rem",
          position: "relative",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: "-40px",
            right: "-20px",
            width: "160px",
            height: "160px",
            background: "radial-gradient(circle, rgba(33,150,243,0.15) 0%, transparent 70%)",
            borderRadius: "50%",
            pointerEvents: "none",
          }}
        />
        <h1
          style={{
            fontSize: "2rem",
            margin: 0,
            color: "#fff",
            fontWeight: 800,
            letterSpacing: "-0.03em",
          }}
        >
          QPP Dashboard{" "}
          <span
            style={{
              background: "linear-gradient(135deg, #2196f3, #4caf50)",
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
              backgroundClip: "text",
            }}
          >
            v2.0
          </span>
        </h1>
        <p
          style={{
            margin: "0.5rem 0 0",
            color: "#8a8d9b",
            fontSize: "1rem",
          }}
        >
          Smart Orchestration • Multi-Brain • Dynamic Planning
        </p>
        <nav
          aria-label="Primary navigation"
          style={{
            marginTop: "1rem",
            display: "flex",
            gap: "0.75rem",
            flexWrap: "wrap",
          }}
        >
          {[
            { to: "/", label: "Runs" },
            { to: "/memory", label: "Memory" },
            { to: "/skills", label: "Skills" },
            { to: "/approvals", label: "Approvals" },
            { to: "/settings", label: "Settings" },
            { to: "/doctor", label: "Doctor" },
          ].map((link) => (
            <Link
              key={link.to}
              to={link.to}
              style={{
                color: "#90caf9",
                textDecoration: "none",
                fontWeight: 600,
                padding: "0.4rem 0.8rem",
                borderRadius: "6px",
                background: "rgba(255,255,255,0.03)",
                border: "1px solid #232536",
                transition: "all 0.15s ease",
              }}
              aria-label={link.label}
            >
              {link.label}
            </Link>
          ))}
        </nav>
      </header>

      {/* Status Cards */}
      <section aria-label="Status summary" style={{ display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "2rem" }}>
        <div
          style={{
            padding: "1.25rem",
            borderRadius: "12px",
            flex: 1,
            minWidth: "220px",
            background: "rgba(255,255,255,0.03)",
            border: "1px solid #232536",
            boxShadow: "0 4px 12px rgba(0,0,0,0.3)",
          }}
          aria-live="polite"
        >
          <h2 style={{ margin: "0 0 0.5rem", fontSize: "0.85rem", color: "#8a8d9b", textTransform: "uppercase", letterSpacing: "0.08em" }}>
            Turn Counter
          </h2>
          <p style={{ margin: 0, fontSize: "1.75rem", fontWeight: 700, color: "#fff" }}>
            {turnCount !== null ? turnCount : "—"}
          </p>
        </div>
        <div
          style={{
            padding: "1.25rem",
            borderRadius: "12px",
            flex: 1,
            minWidth: "220px",
            background: budgetWarning ? "rgba(245,158,11,0.08)" : "rgba(255,255,255,0.03)",
            border: budgetWarning ? "2px solid #f59e0b" : "1px solid #232536",
            boxShadow: budgetWarning ? "0 4px 12px rgba(245,158,11,0.15)" : "0 4px 12px rgba(0,0,0,0.2)",
          }}
          aria-live="polite"
        >
          <h2 style={{ margin: "0 0 0.5rem", fontSize: "0.85rem", color: "#8a8d9b", textTransform: "uppercase", letterSpacing: "0.08em" }}>
            Budget Warning
          </h2>
          <p style={{ margin: 0, fontWeight: 700, fontSize: "1.25rem", color: budgetWarning ? "#fbbf24" : "#4caf50" }}>
            {budgetWarning ? "At 80% — review usage." : "Within budget."}
          </p>
        </div>
      </section>

      {/* Quick Actions */}
      <section aria-label="Quick actions" style={{ marginBottom: "2rem" }}>
        <h2 style={{ fontSize: "1.25rem", marginBottom: "0.75rem", color: "#fff", fontWeight: 700 }}>
          Quick Actions
        </h2>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
          <Link
            to="/runs/new"
            style={{
              padding: "0.6rem 1.2rem",
              background: "linear-gradient(135deg, #2196f3, #1565c0)",
              color: "#fff",
              borderRadius: "8px",
              textDecoration: "none",
              fontWeight: 700,
              boxShadow: "0 4px 12px rgba(33,150,243,0.35)",
              transition: "transform 0.1s ease",
            }}
            aria-label="Start a new run"
          >
            Start Run
          </Link>
          <Link
            to="/approvals"
            style={{
              padding: "0.6rem 1.2rem",
              background: "rgba(255,255,255,0.05)",
              color: "#e0e0e8",
              border: "1px solid #232536",
              borderRadius: "8px",
              textDecoration: "none",
              fontWeight: 600,
            }}
            aria-label="View pending approvals"
          >
            Pending Approvals
          </Link>
          <Link
            to="/doctor"
            style={{
              padding: "0.6rem 1.2rem",
              background: "rgba(255,255,255,0.05)",
              color: "#e0e0e8",
              border: "1px solid #232536",
              borderRadius: "8px",
              textDecoration: "none",
              fontWeight: 600,
            }}
            aria-label="Run doctor diagnostics"
          >
            Doctor
          </Link>
        </div>
      </section>

      {/* Providers */}
      <section
        aria-label="Providers"
        style={{
          marginBottom: "2rem",
          padding: "1.25rem",
          background: "linear-gradient(135deg, rgba(139,92,246,0.1), rgba(33,150,243,0.05))",
          border: "1px solid rgba(139,92,246,0.25)",
          borderRadius: "12px",
        }}
      >
        <h2 style={{ fontSize: "1rem", margin: "0 0 1rem", color: "#c4b5fd", fontWeight: 700 }}>
          Supported Brain Providers (v2.0)
        </h2>
        <ul style={{ margin: 0, paddingLeft: "1.25rem", color: "#ddd" }}>
          <li>
            <strong style={{ color: "#fff" }}>Qwen</strong> — chat.qwen.ai (default, backward compatible, multi-turn reasoning)
          </li>
          <li>
            <strong style={{ color: "#fff" }}>DeepSeek</strong> — chat.deepseek.com + variants, DeepThink R1 with automatic &lt;think&gt; stripping
          </li>
          <li>Dynamic AI plan decomposition — asks the brain to generate steps before execution</li>
          <li>Smart pipeline with step-by-step proceed, visual results, and adaptive framing</li>
          <li>Provider detection via URL origin; explicit override when <code>auto_detect</code> is disabled</li>
          <li>Provider-mismatch guard: explicit consent required for rebinding</li>
        </ul>
      </section>

      {/* Recovery */}
      <section
        aria-label="Error recovery"
        style={{
          marginBottom: "2rem",
          padding: "1.25rem",
          background: "linear-gradient(135deg, rgba(245,158,11,0.08), rgba(245,158,11,0.02))",
          border: "1px solid rgba(245,158,11,0.25)",
          borderRadius: "12px",
        }}
      >
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.75rem", color: "#fbbf24", fontWeight: 700 }}>
          Recovery Hints
        </h2>
        <ul style={{ margin: 0, paddingLeft: "1.25rem", color: "#ddd" }}>
          <li>Sandbox unavailable: Check Docker / Podman installation and daemon health.</li>
          <li>Approval denied: Review the approval request; edit arguments if needed.</li>
          <li>Loop guard triggered: Same arguments or errors occurred repeatedly — review manually.</li>
          <li>Policy denied: Hard deny list triggered; check policy configuration.</li>
          <li>Provider mismatch: Run bound to a different brain (Qwen vs DeepSeek). Rebind with consent or start a new run.</li>
          <li>DOM broken: Selectors may have changed. Use Doctor check (<code>window.qppDoctor()</code>) or manual relay fallback.</li>
          <li>Rate limits / busy: Auto-send applies jitter and wider delays; manual relay provides a safe fallback.</li>
        </ul>
      </section>

      {/* Accessibility */}
      <section
        aria-label="Accessibility notes"
        style={{
          padding: "1.25rem",
          background: "linear-gradient(135deg, rgba(34,197,94,0.08), rgba(34,197,94,0.02))",
          border: "1px solid rgba(34,197,94,0.25)",
          borderRadius: "12px",
        }}
      >
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.75rem", color: "#4ade80", fontWeight: 700 }}>
          Accessibility & Smart UX
        </h2>
        <p style={{ margin: 0, color: "#ddd", lineHeight: 1.5 }}>
          The v2.0 dashboard uses a modern dark theme with high-contrast text, semantic headings,
          focus-visible outlines, and keyboard-accessible navigation. The smart pipeline shows
          AI-generated plans with visual progress, step cards, and adaptive result framing.
        </p>
      </section>
    </div>
  );
}
