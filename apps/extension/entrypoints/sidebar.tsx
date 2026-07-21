import React, { useState, useEffect } from "react";

export default function Sidebar() {
  const [armed, setArmed] = useState(false);
  const [daemonStatus, setDaemonStatus] = useState("unknown");
  const [runId, setRunId] = useState<string | null>(null);
  const [provider, setProvider] = useState<string>("qwen");
  const [promptPreview, setPromptPreview] = useState("");
  const [manualPanelOpen, setManualPanelOpen] = useState(false);
  const [approvalPending, setApprovalPending] = useState(false);
  const [mismatch, setMismatch] = useState<{expected:string, attempted:string} | null>(null);

  useEffect(() => {
    chrome.storage.local.get(["daemonConnected", "runId", "armed", "provider", "boundProvider"]).then((data) => {
      setDaemonStatus(data.daemonConnected ? "connected" : "disconnected");
      setRunId(data.runId ?? null);
      setArmed(!!data.armed);
      setProvider((data.provider || data.boundProvider || "qwen") as string);
    });
    const listener = (msg: any) => {
      if (msg.type === "state_change") {
        setArmed(msg.armed);
        setDaemonStatus(msg.daemonStatus ?? "unknown");
        setRunId(msg.runId);
        if (msg.provider) setProvider(msg.provider);
      }
      if (msg.type === "daemon_message") {
        const payload = msg.payload;
        if (payload?.type === "provider_mismatch") {
          setMismatch({ expected: payload.expected_provider, attempted: payload.attempted_provider });
        }
        if (payload?.type === "rebind_ok" || payload?.type === "run_created") {
          if (payload.provider) setProvider(payload.provider);
          setMismatch(null);
        }
        if (payload?.type === "inject_prompt") {
          setPromptPreview(payload.prompt || "");
          if (payload.provider) setProvider(payload.provider);
        }
      }
    };
    chrome.runtime.onMessage.addListener(listener);
    return () => chrome.runtime.onMessage.removeListener(listener);
  }, []);

  const handleStartRun = () => {
    // Detect provider from active tab URL or use override
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      const url = tabs[0]?.url || "";
      let detected = "qwen";
      if (url.includes("chat.deepseek.com")) detected = "deepseek";
      chrome.storage.local.get(["brain_config"]).then((cfg) => {
        const autoDetect = cfg?.brain_config?.auto_detect !== false;
        const providerToUse = autoDetect ? detected : (provider || "qwen");
        chrome.runtime.sendMessage({ type: "start_run", provider: providerToUse, origin: url }).then((res: any) => {
          if (res?.runId) {
            setRunId(res.runId);
            setArmed(true);
            setProvider(res.provider || providerToUse);
            chrome.storage.local.set({ armed: true, runId: res.runId, provider: res.provider || providerToUse });
          }
        });
      });
    });
  };

  const handlePauseCancel = () => {
    chrome.runtime.sendMessage({ type: "cancel_run", runId });
    setArmed(false);
    setApprovalPending(false);
    setMismatch(null);
    chrome.storage.local.set({ armed: false, provider: null, boundProvider: null });
  };

  const handleRebind = () => {
    if (!mismatch) return;
    chrome.runtime.sendMessage({ type: "rebind_run", runId, provider: mismatch.attempted, consent: true });
    setProvider(mismatch.attempted);
    setMismatch(null);
  };

  return (
    <div className="qpp-sidebar" style={{ fontFamily: "system-ui, sans-serif", padding: "1rem", background: "#1a1a2e", color: "#eee", borderRadius: "8px", maxWidth: "320px" }}>
      <h2 style={{ marginTop: 0 }}>QPP v1.8 — Multi-Brain</h2>
      <div style={{ marginBottom: "0.5rem", fontSize: "0.85rem" }}>
        <strong>Daemon:</strong> <span style={{ color: daemonStatus === "connected" ? "#4caf50" : "#f44336" }}>{daemonStatus}</span>
      </div>
      <div style={{ marginBottom: "0.5rem", fontSize: "0.85rem" }}>
        <strong>Interceptor:</strong> <span style={{ color: armed ? "#4caf50" : "#9e9e9e" }}>{armed ? "ARMED" : "DISARMED"}</span>
      </div>
      <div style={{ marginBottom: "0.5rem", fontSize: "0.85rem" }}>
        <strong>Provider:</strong> <span style={{ background: provider === "deepseek" ? "#0d7c66" : "#4a0d8a", color: "#fff", padding: "0.2rem 0.5rem", borderRadius: "10px" }}>{provider}</span>
      </div>
      {mismatch && (
        <div style={{ background: "#e91e63", color: "#fff", padding: "0.5rem", borderRadius: "4px", fontSize: "0.8rem", marginBottom: "0.5rem" }}>
          <strong>Provider Mismatch</strong><br />
          Expected: {mismatch.expected} vs Attempted: {mismatch.attempted}<br />
          <button onClick={handleRebind} style={{ marginTop: "0.4rem", padding: "0.3rem 0.6rem", background: "#fff", color: "#e91e63", border: "none", borderRadius: "4px", cursor: "pointer" }}>Rebind with Consent</button>
        </div>
      )}
      <div style={{ marginBottom: "0.5rem" }}>
        <button onClick={handleStartRun} disabled={armed} style={{ padding: "0.5rem 1rem", borderRadius: "4px", border: "none", background: armed ? "#555" : "#2196f3", color: "#fff", cursor: armed ? "not-allowed" : "pointer" }}>
          Start Run ({provider})
        </button>
      </div>
      {armed && (
        <>
          <div style={{ marginBottom: "0.5rem", fontSize: "0.8rem", border: "1px solid #333", borderRadius: "4px", padding: "0.5rem" }}>
            <strong>Prompt Preview (daemon-driven v1.8, provider-aware)</strong>
            <pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-word", background: "#111", padding: "0.25rem", borderRadius: "2px", maxHeight: "120px", overflow: "auto" }}>{promptPreview || "(waiting for daemon inject_prompt...)"}</pre>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.5rem" }}>
            <button onClick={() => setApprovalPending(true)} style={{ flex: 1, padding: "0.4rem", background: "#4caf50", border: "none", borderRadius: "4px", color: "#fff" }}>Approve</button>
            <button onClick={() => setApprovalPending(false)} style={{ flex: 1, padding: "0.4rem", background: "#f44336", border: "none", borderRadius: "4px", color: "#fff" }}>Reject</button>
          </div>
          <div style={{ marginBottom: "0.5rem" }}>
            <button onClick={() => setManualPanelOpen(!manualPanelOpen)} style={{ width: "100%", padding: "0.4rem", background: "#ff9800", border: "none", borderRadius: "4px", color: "#fff" }}>
              Manual Relay {manualPanelOpen ? "▲" : "▼"} (same parser)
            </button>
          </div>
          {manualPanelOpen && (
            <div style={{ border: "1px solid #333", borderRadius: "4px", padding: "0.5rem", fontSize: "0.8rem" }}>
              <p><strong>Copy Prompt</strong></p>
              <textarea readOnly value={promptPreview || ""} style={{ width: "100%", height: "60px", background: "#111", color: "#eee", border: "1px solid #444", borderRadius: "2px", fontSize: "0.75rem" }} />
              <button onClick={() => navigator.clipboard.writeText(promptPreview || "")} style={{ marginTop: "0.25rem", padding: "0.25rem", background: "#9c27b0", border: "none", borderRadius: "2px", color: "#fff" }}>Copy</button>
              <p style={{ marginTop: "0.5rem" }}><strong>Paste Response (Qwen or DeepSeek)</strong></p>
              <textarea id="manual-paste-area" placeholder={`Paste ${provider} response here...`} style={{ width: "100%", height: "60px", background: "#111", color: "#eee", border: "1px solid #444", borderRadius: "2px", fontSize: "0.75rem" }} />
              <button onClick={() => {
                const el = document.getElementById("manual-paste-area") as HTMLTextAreaElement;
                chrome.runtime.sendMessage({ type: "manual_relay", responseText: el?.value || "", provider });
              }} style={{ marginTop: "0.25rem", padding: "0.25rem", background: "#2196f3", border: "none", borderRadius: "2px", color: "#fff" }}>Submit Response</button>
            </div>
          )}
          <button onClick={handlePauseCancel} style={{ width: "100%", padding: "0.4rem", background: "#777", border: "none", borderRadius: "4px", color: "#fff", marginTop: "0.5rem" }}>Pause / Cancel</button>
        </>
      )}
    </div>
  );
}
