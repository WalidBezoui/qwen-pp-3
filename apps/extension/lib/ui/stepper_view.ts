/**
 * Smart Visual Orchestration Stepper View — QPP v2.0
 * Beautiful, adaptive, and intelligent pipeline visualization.
 * Features: AI plan review banner, step cards with rich results,
 * progress visualization, active step highlighting, and responsive layout.
 */

export interface StepData {
  step_id: number;
  title: string;
  description: string;
  tool_hint?: string | null;
  status: string;
  retry_count?: number;
  max_retries?: number;
  result?: any;
  error?: string | null;
}

export interface PlanData {
  plan_id: string;
  task: string;
  provider_id: string;
  steps: StepData[];
  current_step_index: number;
  status: string;
}

export function renderStepperView(plan: PlanData | null): string {
  if (!plan || !plan.steps || plan.steps.length === 0) {
    return `
      <div style="padding: 1.2rem; background: linear-gradient(135deg, #181a25, #0f1019); border: 1px solid #2a2d3a; border-radius: 12px; color: #a8aab8; font-size: 0.9rem; text-align: center; box-shadow: 0 8px 24px rgba(0,0,0,0.4);">
        <div style="font-size: 1.5rem; margin-bottom: 0.5rem;">🎯</div>
        <h4 style="margin: 0; color: #e0e0e8; font-weight: 600;">No Active Pipeline</h4>
        <p style="margin: 0.3rem 0 0; color: #888;">Start a run to see the smart orchestration pipeline in action.</p>
      </div>`;
  }

  const totalSteps = plan.steps.length;
  const currentIdx = Math.min(plan.current_step_index, totalSteps - 1);
  const completedCount = plan.steps.filter(s => s.status === "completed").length;
  const progressPct = Math.round((completedCount / totalSteps) * 100);
  const isAwaitingApproval = plan.status === "awaiting_approval";
  const isInProgress = plan.status === "in_progress";
  const isComplete = plan.status === "completed";

  // Beautiful banner based on state
  let bannerHtml = "";
  if (isAwaitingApproval) {
    bannerHtml = `
      <div style="position: relative; overflow: hidden; background: linear-gradient(135deg, #1b3a2b 0%, #0d2a1e 100%); border: 2px solid #2e7d32; border-radius: 12px; padding: 1.2rem; margin-bottom: 1.2rem; box-shadow: 0 6px 20px rgba(46, 125, 50, 0.35);">
        <div style="position: absolute; top: -20px; right: -20px; width: 100px; height: 100px; background: rgba(255,255,255,0.03); border-radius: 50%;"></div>
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 1rem; position: relative; z-index: 1;">
          <div>
            <h4 style="margin: 0; color: #4caf50; font-size: 1.05rem; display: flex; align-items: center; gap: 0.5rem; letter-spacing: 0.02em;">
              <span style="font-size: 1.2rem;">📋</span> AI Plan Ready — Review & Proceed
            </h4>
            <p style="margin: 0.4rem 0 0; color: #c8e6c9; font-size: 0.82rem; line-height: 1.4;">
              The AI decomposed your task into <strong>${totalSteps} intelligent steps</strong>. Review the steps below and click <strong>Proceed</strong> to start execution step-by-step.
            </p>
          </div>
          <button id="qpp-proceed-plan-btn" style="background: linear-gradient(135deg, #2e7d32, #43a047); color: #fff; border: 1px solid #66bb6a; border-radius: 8px; padding: 0.7rem 1.6rem; font-size: 0.92rem; font-weight: 700; cursor: pointer; box-shadow: 0 4px 14px rgba(46, 125, 50, 0.4), inset 0 1px 0 rgba(255,255,255,0.1); display: flex; align-items: center; gap: 0.5rem; transition: all 0.15s ease; white-space: nowrap; letter-spacing: 0.01em;" onmouseover="this.style.transform='translateY(-2px)';this.style.boxShadow='0 6px 20px rgba(46,125,50,0.5)'" onmouseout="this.style.transform='translateY(0)';this.style.boxShadow='0 4px 14px rgba(46,125,50,0.4), inset 0 1px 0 rgba(255,255,255,0.1)'">
            ▶ PROCEED
          </button>
        </div>
      </div>`;
  } else if (isInProgress) {
    bannerHtml = `
      <div style="background: linear-gradient(135deg, #0d2b4f 0%, #0a1f3a 100%); border: 2px solid #2196f3; border-radius: 12px; padding: 1rem; margin-bottom: 1.2rem; box-shadow: 0 6px 20px rgba(33, 150, 243, 0.35);">
        <div style="display: flex; align-items: center; gap: 0.6rem;">
          <span style="font-size: 1.3rem; animation: pulse 2s infinite;">⚡</span>
          <h4 style="margin: 0; color: #2196f3; font-size: 1rem; letter-spacing: 0.02em;">Implementation In Progress</h4>
        </div>
        <p style="margin: 0.3rem 0 0; color: #90caf9; font-size: 0.8rem;">Active step: <strong>${plan.steps[currentIdx]?.title || "Unknown"}</strong></p>
      </div>`;
  } else if (isComplete) {
    bannerHtml = `
      <div style="background: linear-gradient(135deg, #1b4f1e 0%, #123d14 100%); border: 2px solid #4caf50; border-radius: 12px; padding: 1rem; margin-bottom: 1.2rem; box-shadow: 0 6px 20px rgba(76, 175, 80, 0.35);">
        <h4 style="margin: 0; color: #4caf50; font-size: 1rem; display: flex; align-items: center; gap: 0.5rem; letter-spacing: 0.02em;">
          <span>✅</span> Pipeline Complete
        </h4>
        <p style="margin: 0.3rem 0 0; color: #a5d6a7; font-size: 0.8rem;">All ${totalSteps} steps executed successfully. Review results below.</p>
      </div>`;
  }

  // Build step cards with rich visual hierarchy
  let stepsHtml = "";
  plan.steps.forEach((step, idx) => {
    const isCompleted = step.status === "completed";
    const isExecuting = step.status === "executing";
    const isFailed = step.status === "failed";
    const isRetrying = step.status === "retrying";
    const isPending = step.status === "pending";
    const isActive = idx === currentIdx && (isInProgress || isAwaitingApproval);

    let cardBorder = "1px solid #26283d";
    let cardShadow = "0 2px 6px rgba(0,0,0,0.25)";
    if (isActive && isExecuting) {
      cardBorder = "2px solid #2196f3";
      cardShadow = "0 4px 16px rgba(33, 150, 243, 0.35)";
    } else if (isActive && isAwaitingApproval) {
      cardBorder = "2px solid #ff9800";
      cardShadow = "0 4px 16px rgba(255, 152, 0, 0.3)";
    } else if (isCompleted) {
      cardBorder = "1px solid #2e7d32";
      cardShadow = "0 2px 6px rgba(46, 125, 50, 0.15)";
    }

    let icon = "⏳";
    let statusText = "PENDING";
    let statusColor = "#8a8d9b";
    let statusBg = "#222436";
    if (isCompleted) { icon = "✅"; statusText = "COMPLETED"; statusColor = "#4caf50"; statusBg = "#1b3323"; }
    else if (isExecuting) { icon = "⚡"; statusText = "IN PROGRESS"; statusColor = "#ff9800"; statusBg = "#3a2d1a"; }
    else if (isRetrying) { icon = "🔄"; statusText = `RETRY ${step.retry_count || 1}/${step.max_retries || 3}`; statusColor = "#e91e63"; statusBg = "#3a1a28"; }
    else if (isFailed) { icon = "❌"; statusText = "FAILED"; statusColor = "#f44336"; statusBg = "#3a1a1a"; }

    // Beautiful result preview with framing
    let resultPreview = "";
    if (step.result) {
      const resStr = typeof step.result === "string" ? step.result : JSON.stringify(step.result, null, 2);
      const preview = resStr.length > 300 ? resStr.substring(0, 300) + "…" : resStr;
      resultPreview = `
        <div style="margin-top: 0.75rem; background: linear-gradient(135deg, #0b0c14, #121320); border: 1px solid #1a1b28; border-radius: 6px; padding: 0.7rem; color: #a6e22e; font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.82rem; line-height: 1.45; box-shadow: inset 0 1px 3px rgba(0,0,0,0.3);">
          <div style="display: flex; align-items: center; gap: 0.3rem; margin-bottom: 0.3rem; font-size: 0.75rem; color: #888; text-transform: uppercase; letter-spacing: 0.05em;">
            <span>📊</span> Result
          </div>
          <pre style="margin: 0; white-space: pre-wrap; word-break: break-word; overflow-x: hidden;">${preview}</pre>
        </div>`;
    } else if (step.error) {
      resultPreview = `
        <div style="margin-top: 0.75rem; background: linear-gradient(135deg, #1a0f14, #16121a); border: 1px solid #3a1a28; border-radius: 6px; padding: 0.7rem; color: #ff5252; font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.82rem; line-height: 1.45; box-shadow: inset 0 1px 3px rgba(0,0,0,0.3);">
          <div style="display: flex; align-items: center; gap: 0.3rem; margin-bottom: 0.3rem; font-size: 0.75rem; color: #f77; text-transform: uppercase; letter-spacing: 0.05em;">
            <span>⚠️</span> Error
          </div>
          <div style="white-space: pre-wrap; word-break: break-word;">${step.error}</div>
        </div>`;
    }

    // Step number circle
    const numberCircle = isActive ? `
      <span style="display: flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 50%; font-weight: 800; font-size: 0.85rem; box-shadow: 0 2px 8px rgba(0,0,0,0.4); ${isAwaitingApproval ? 'background: linear-gradient(135deg, #ff9800, #f57c00); color: #fff;' : 'background: linear-gradient(135deg, #2196f3, #1565c0); color: #fff;'}">
        ${step.step_id}
      </span>` : `
      <span style="display: flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 50%; font-weight: 700; font-size: 0.85rem; box-shadow: 0 1px 4px rgba(0,0,0,0.3); background: ${statusBg}; color: ${statusColor};">
        ${step.step_id}
      </span>`;

    stepsHtml += `
      <div style="background: #121320; border: ${cardBorder}; border-radius: 10px; padding: 1rem; margin-bottom: 0.75rem; box-shadow: ${cardShadow}; transition: all 0.2s ease; position: relative; overflow: hidden;">
        ${isActive ? `<div style="position: absolute; top: 0; left: 0; width: 4px; height: 100%; background: linear-gradient(180deg, #ff9800, #2196f3); border-top-left-radius: 10px; border-bottom-left-radius: 10px;"></div>` : ""}
        <div style="display: flex; gap: 0.85rem; align-items: flex-start;">
          ${numberCircle}
          <div style="flex: 1; min-width: 0;">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; flex-wrap: wrap;">
              <div>
                <h4 style="margin: 0 0 0.15rem; color: #fff; font-size: 0.95rem; font-weight: 600; letter-spacing: 0.01em;">Step ${step.step_id}: ${step.title}</h4>
                <p style="margin: 0; color: #8a8d9b; font-size: 0.8rem; line-height: 1.35;">${step.description}${step.tool_hint ? ` <span style="color: #2196f3; font-size: 0.75rem; background: rgba(33,150,243,0.1); padding: 0.05rem 0.35rem; border-radius: 4px; margin-left: 0.3rem; font-weight: 600;">${step.tool_hint}</span>` : ""}</p>
              </div>
              <span style="display: inline-flex; align-items: center; gap: 0.3rem; background: ${statusBg}; color: ${statusColor}; padding: 0.25rem 0.7rem; border-radius: 12px; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.04em; white-space: nowrap; box-shadow: 0 1px 4px rgba(0,0,0,0.3);">
                <span>${icon}</span> ${statusText}
              </span>
            </div>
            ${resultPreview}
          </div>
        </div>
      </div>`;
  });

  return `
    <div style="background: linear-gradient(135deg, #0b0c14 0%, #121320 100%); border: 1px solid #232536; border-radius: 14px; padding: 1.2rem; margin-bottom: 1.2rem; box-shadow: 0 10px 30px rgba(0,0,0,0.6);">
      <!-- Header -->
      <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 0.9rem; flex-wrap: wrap; gap: 0.8rem;">
        <div>
          <h3 style="margin: 0; font-size: 1.15rem; color: #fff; display: flex; align-items: center; gap: 0.6rem; letter-spacing: 0.02em;">
            <span>🎯</span> Task Pipeline
          </h3>
          <p style="margin: 0.3rem 0 0; color: #8a8d9b; font-size: 0.85rem;">${plan.task}</p>
        </div>
        <div style="text-align: right;">
          <span style="font-size: 0.9rem; font-weight: 700; color: ${isAwaitingApproval ? '#ff9800' : isComplete ? '#4caf50' : '#2196f3'};">${progressPct}% Complete</span>
          <div style="font-size: 0.75rem; color: #777;">${completedCount} / ${totalSteps} Steps</div>
        </div>
      </div>

      ${bannerHtml}

      <!-- Progress Bar -->
      <div style="width: 100%; height: 7px; background: #1c1e2e; border-radius: 4px; overflow: hidden; margin-bottom: 1.2rem; box-shadow: inset 0 1px 3px rgba(0,0,0,0.5);">
        <div style="width: ${progressPct}%; height: 100%; background: linear-gradient(90deg, #2196f3, #4caf50, #ff9800); border-radius: 4px; transition: width 0.5s ease; box-shadow: 0 0 8px rgba(33,150,243,0.3);"></div>
      </div>

      <!-- Steps -->
      <div style="max-height: 420px; overflow-y: auto; padding-right: 0.3rem;">
        ${stepsHtml}
      </div>
    </div>
  `;
}
