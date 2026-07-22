/**
 * Visual Orchestration Stepper View for QPP Overlay (Shadow DOM compatible).
 * Renders dynamic AI task pipeline, interactive plan approval ("Proceed" workflow), and step progress.
 */

export interface StepData {
  step_id: number;
  title: string;
  description: string;
  tool_hint?: string | null;
  status: string; // pending, executing, retrying, completed, failed, skipped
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
  status: string; // awaiting_approval, in_progress, completed, failed
}

export function renderStepperView(plan: PlanData | null): string {
  if (!plan || !plan.steps || plan.steps.length === 0) {
    return `<div style="padding: 0.8rem; background: #12131c; border-radius: 6px; color: #888; font-size: 0.85rem;">No active orchestration plan...</div>`;
  }

  const totalSteps = plan.steps.length;
  const currentIdx = Math.min(plan.current_step_index, totalSteps - 1);
  const completedCount = plan.steps.filter(s => s.status === "completed").length;
  const progressPct = Math.round((completedCount / totalSteps) * 100);

  const isAwaitingApproval = plan.status === "awaiting_approval";

  let proceedBanner = "";
  if (isAwaitingApproval) {
    proceedBanner = `
      <div style="background: linear-gradient(135deg, #1b3a2b, #12241b); border: 2px solid #2e7d32; border-radius: 8px; padding: 1rem; margin-bottom: 1rem; box-shadow: 0 4px 16px rgba(46, 125, 50, 0.3);">
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <div>
            <h4 style="margin: 0; color: #4caf50; font-size: 1rem; display: flex; align-items: center; gap: 0.4rem;">
              <span>📋 AI Plan Generated — Ready for Review</span>
            </h4>
            <div style="color: #c8e6c9; font-size: 0.82rem; margin-top: 0.2rem;">
              The AI has created a ${totalSteps}-step plan for your task. Review the steps below and click Proceed when ready.
            </div>
          </div>
          <button id="qpp-proceed-plan-btn" style="background: #2e7d32; hover:background: #388e3c; color: #fff; border: 1px solid #66bb6a; border-radius: 6px; padding: 0.6rem 1.4rem; font-size: 0.92rem; font-weight: bold; cursor: pointer; box-shadow: 0 4px 12px rgba(0,0,0,0.4); display: flex; align-items: center; gap: 0.4rem; transition: transform 0.1s;">
            ▶ PROCEED TO IMPLEMENTATION
          </button>
        </div>
      </div>
    `;
  }

  let stepsHtml = "";

  plan.steps.forEach((step, idx) => {
    let badgeBg = "#222436", badgeColor = "#8a8d9b", icon = "⏳", statusText = "PENDING";

    if (step.status === "completed") {
      badgeBg = "#1b3323"; badgeColor = "#4caf50"; icon = "✔"; statusText = "DONE";
    } else if (step.status === "executing") {
      badgeBg = "#3a2d1a"; badgeColor = "#ff9800"; icon = "⚡"; statusText = "IN PROGRESS";
    } else if (step.status === "retrying") {
      badgeBg = "#3a1a28"; badgeColor = "#e91e63"; icon = "🔄"; statusText = `RETRYING (${step.retry_count || 1}/${step.max_retries || 3})`;
    } else if (step.status === "failed") {
      badgeBg = "#3a1a1a"; badgeColor = "#f44336"; icon = "❌"; statusText = "FAILED";
    }

    const isActive = idx === currentIdx && plan.status === "in_progress";
    const borderStyle = isActive ? "2px solid #2196f3" : "1px solid #26283d";

    let resultPreview = "";
    if (step.result) {
      const resStr = typeof step.result === "string" ? step.result : JSON.stringify(step.result, null, 2);
      resultPreview = `<div style="margin-top: 0.5rem; font-family: monospace; font-size: 0.78rem; background: #0b0c14; border: 1px solid #1a1b28; padding: 0.5rem 0.7rem; border-radius: 4px; color: #a6e22e; max-height: 120px; overflow-y: auto; white-space: pre-wrap;">${resStr.substring(0, 300)}${resStr.length > 300 ? "..." : ""}</div>`;
    } else if (step.error) {
      resultPreview = `<div style="margin-top: 0.5rem; font-family: monospace; font-size: 0.78rem; background: #261014; border: 1px solid #4a151b; padding: 0.5rem 0.7rem; border-radius: 4px; color: #ff5252;">${step.error}</div>`;
    }

    stepsHtml += `
      <div class="qpp-step-card" style="background: #121320; border: ${borderStyle}; border-radius: 8px; padding: 0.8rem; margin-bottom: 0.6rem; box-shadow: 0 2px 6px rgba(0,0,0,0.3);">
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <div style="display: flex; align-items: center; gap: 0.7rem;">
            <span style="display: flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 50%; background: ${badgeBg}; color: ${badgeColor}; font-size: 0.85rem; font-weight: bold;">${icon}</span>
            <div>
              <strong style="color: #fff; font-size: 0.9rem;">Step ${step.step_id}: ${step.title}</strong>
              <div style="color: #8a8d9b; font-size: 0.8rem; margin-top: 0.15rem;">${step.description}</div>
            </div>
          </div>
          <span style="background: ${badgeBg}; color: ${badgeColor}; padding: 0.15rem 0.6rem; border-radius: 10px; font-size: 0.72rem; font-weight: bold;">${statusText}</span>
        </div>
        ${resultPreview}
      </div>
    `;
  });

  return `
    <div class="qpp-orchestration-container" style="background: #0b0c14; border: 1px solid #232536; border-radius: 10px; padding: 1rem; margin-bottom: 1.2rem; box-shadow: 0 4px 20px rgba(0,0,0,0.5);">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.8rem;">
        <div>
          <h3 style="margin: 0; font-size: 1.05rem; color: #fff; display: flex; align-items: center; gap: 0.5rem;">
            <span>🎯 Task Orchestration Pipeline</span>
            <span style="font-size: 0.72rem; background: ${isAwaitingApproval ? '#ff9800' : '#2196f3'}; color: #fff; padding: 0.15rem 0.5rem; border-radius: 10px; font-weight: bold;">
              ${isAwaitingApproval ? 'AWAITING APPROVAL' : 'v2.0 AGENTIC'}
            </span>
          </h3>
          <div style="font-size: 0.8rem; color: #888; margin-top: 0.2rem;">Goal: ${plan.task}</div>
        </div>
        <div style="text-align: right;">
          <span style="font-size: 0.85rem; font-weight: bold; color: ${isAwaitingApproval ? '#ff9800' : '#4caf50'};">${progressPct}% Complete</span>
          <div style="font-size: 0.75rem; color: #888;">${completedCount} / ${totalSteps} Steps Done</div>
        </div>
      </div>

      ${proceedBanner}

      <!-- Progress Bar -->
      <div style="width: 100%; height: 6px; background: #1c1e2e; border-radius: 3px; overflow: hidden; margin-bottom: 1rem;">
        <div style="width: ${progressPct}%; height: 100%; background: linear-gradient(90deg, #2196f3, #4caf50); transition: width 0.3s ease;"></div>
      </div>

      <!-- Steps List -->
      <div style="max-height: 400px; overflow-y: auto; padding-right: 0.2rem;">
        ${stepsHtml}
      </div>
    </div>
  `;
}
