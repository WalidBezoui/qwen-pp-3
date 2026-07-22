/**
 * Rich Markdown & Visual Content Renderer for QPP Overlay (Shadow DOM compatible).
 * Formats GFM Markdown, code blocks, directory trees, tables, and callouts into clean HTML.
 */

export function renderMarkdownToHtml(markdown: string): string {
  if (!markdown || typeof markdown !== "string") return "";

  let text = markdown.trim();

  // Escape HTML tags inside markdown text to prevent XSS while allowing our rendered elements
  function escapeHtml(str: string): string {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // 1. Process Fenced Code Blocks (```lang ... ```)
  const codeBlocks: string[] = [];
  text = text.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
    const language = (lang || "code").toLowerCase();
    const rawCode = code.trim();
    const escapedCode = escapeHtml(rawCode);
    const blockId = `qpp-code-${Math.random().toString(36).substring(2, 9)}`;

    // Check if code looks like a Directory Tree structure
    if (rawCode.includes("├──") || rawCode.includes("└──") || rawCode.includes("│")) {
      const treeHtml = renderDirectoryTree(rawCode);
      const placeholder = `__QPP_TREE_BLOCK_${codeBlocks.length}__`;
      codeBlocks.push(treeHtml);
      return placeholder;
    }

    const html = `
      <div class="qpp-code-card" style="margin: 0.8rem 0; background: #12131c; border: 1px solid #2d2f45; border-radius: 8px; overflow: hidden; font-family: monospace;">
        <div style="display: flex; justify-content: space-between; align-items: center; background: #1a1b28; padding: 0.4rem 0.8rem; border-bottom: 1px solid #2d2f45; font-size: 0.75rem; color: #8a8d9b;">
          <span style="font-weight: bold; text-transform: uppercase; color: #64b5f6;">${language}</span>
          <button onclick="navigator.clipboard.writeText(document.getElementById('${blockId}').innerText)" style="background: #2a2b3d; border: 1px solid #444; border-radius: 4px; color: #ccc; padding: 0.15rem 0.5rem; font-size: 0.7rem; cursor: pointer;">Copy</button>
        </div>
        <pre id="${blockId}" style="margin: 0; padding: 0.8rem; color: #e0e0e0; font-size: 0.82rem; overflow-x: auto; white-space: pre; line-height: 1.4;"><code>${escapedCode}</code></pre>
      </div>
    `;
    const placeholder = `__QPP_CODE_BLOCK_${codeBlocks.length}__`;
    codeBlocks.push(html);
    return placeholder;
  });

  // 2. Process GitHub-Style Callout Banners (> [!NOTE], [!WARNING], [!TIP])
  text = text.replace(/^&gt;\s*\[!(NOTE|WARNING|TIP|IMPORTANT|CAUTION)\]\s*\n([\s\S]*?)(?=\n\n|$)/gmi, (_, type, body) => {
    const t = type.toUpperCase();
    let bg = "#1e2836", border = "#2196f3", icon = "ℹ️";
    if (t === "WARNING" || t === "CAUTION") { bg = "#36271e"; border = "#ff9800"; icon = "⚠️"; }
    else if (t === "TIP") { bg = "#1e3427"; border = "#4caf50"; icon = "💡"; }
    else if (t === "IMPORTANT") { bg = "#341e2c"; border = "#e91e63"; icon = "📌"; }
    return `<div style="margin: 0.8rem 0; background: ${bg}; border-left: 4px solid ${border}; padding: 0.8rem; border-radius: 4px; color: #eee; font-size: 0.85rem;"><strong style="color: ${border};">${icon} ${t}:</strong> ${escapeHtml(body.trim())}</div>`;
  });

  // 3. Process Headers (#, ##, ###)
  text = text.replace(/^### (.*$)/gim, '<h3 style="color:#64b5f6;font-size:1.05rem;margin:1.2rem 0 0.5rem 0;border-bottom:1px solid #2d2f45;padding-bottom:0.3rem;">$1</h3>');
  text = text.replace(/^## (.*$)/gim, '<h2 style="color:#fff;font-size:1.2rem;margin:1.4rem 0 0.6rem 0;border-bottom:1px solid #3d3f5a;padding-bottom:0.4rem;">$1</h2>');
  text = text.replace(/^# (.*$)/gim, '<h1 style="color:#fff;font-size:1.4rem;margin:1.6rem 0 0.8rem 0;border-bottom:2px solid #2196f3;padding-bottom:0.5rem;">$1</h1>');

  // 4. Process Inline Formatting (bold, italic, inline code)
  text = text.replace(/\*\*(.*?)\*\*/g, '<strong style="color:#fff;">$1</strong>');
  text = text.replace(/\*(.*?)\*/g, '<em>$1</em>');
  text = text.replace(/`([^`]+)`/g, '<code style="background:#1e1f31;color:#ff80ab;padding:0.15rem 0.4rem;border-radius:4px;font-size:0.82rem;font-family:monospace;">$1</code>');

  // 5. Process Lists (- item, * item)
  text = text.replace(/^\s*[-*]\s+(.*$)/gim, '<li style="margin-left:1.2rem;margin-bottom:0.25rem;color:#ddd;line-height:1.4;">$1</li>');

  // 6. Process Paragraphs & Line Breaks
  const lines = text.split("\n");
  const processedLines: string[] = [];
  for (const line of lines) {
    if (line.startsWith("__QPP_CODE_BLOCK_") || line.startsWith("__QPP_TREE_BLOCK_") || line.startsWith("<h") || line.startsWith("<li") || line.startsWith("<div")) {
      processedLines.push(line);
    } else if (line.trim().length > 0) {
      processedLines.push(`<p style="margin: 0.4rem 0; line-height: 1.5; color: #ccc;">${line}</p>`);
    }
  }
  text = processedLines.join("\n");

  // Restore Code Blocks & Trees
  codeBlocks.forEach((html, idx) => {
    text = text.replace(`__QPP_CODE_BLOCK_${idx}__`, html);
    text = text.replace(`__QPP_TREE_BLOCK_${idx}__`, html);
  });

  return text;
}

function renderDirectoryTree(treeText: string): string {
  const lines = treeText.split("\n").filter(l => l.trim().length > 0);
  let treeItemsHtml = "";

  for (const line of lines) {
    const isDir = line.endsWith("/") || line.includes(" (") || !line.includes(".");
    const icon = isDir ? "📁" : "📄";
    const formattedLine = line
      .replace(/├──/g, '<span style="color:#555;">├──</span>')
      .replace(/└──/g, '<span style="color:#555;">└──</span>')
      .replace(/│/g, '<span style="color:#555;">│</span>');
    treeItemsHtml += `<div style="line-height: 1.4; color: #c5c8c6;">${formattedLine.replace(/([^\s│├└─]+)$/, `<span style="color:${isDir ? '#64b5f6' : '#b5bd68'};font-weight:${isDir ? 'bold' : 'normal'};">${icon} $1</span>`)}</div>`;
  }

  return `
    <div class="qpp-tree-card" style="margin: 0.8rem 0; background: #0f1018; border: 1px solid #282a3a; border-radius: 8px; padding: 0.8rem; font-family: monospace; font-size: 0.82rem; overflow-x: auto;">
      <div style="font-size: 0.75rem; color: #888; margin-bottom: 0.5rem; border-bottom: 1px solid #222; padding-bottom: 0.3rem;">🌳 PROJECT STRUCTURE</div>
      ${treeItemsHtml}
    </div>
  `;
}
