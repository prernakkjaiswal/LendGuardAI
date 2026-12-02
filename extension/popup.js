const scanBtn = document.getElementById("scanBtn");
const resultsEl = document.getElementById("results");

function localFallbackScan(payload) {
  const findings = [];
  for (const c of payload.form_controls || []) {
    if (
      c.checked_by_default &&
      /insurance|shield|protect|membership|add-on/i.test(c.label)
    ) {
      findings.push({
        severity: "high",
        title: "Pre-Checked Paid Add-On",
        detail: c.label,
      });
    }
  }
  if (!/key facts statement|\bkfs\b/i.test(payload.visible_text_snippet || "")) {
    findings.push({
      severity: "medium",
      title: "No KFS Disclosure Visible",
      detail: "Request the RBI Key Facts Statement before e-signing.",
    });
  }
  return {
    risk_score: Math.min(100, findings.length * 25),
    safe_to_proceed: findings.length === 0,
    findings,
  };
}

function renderReport(report, sourceLabel) {
  const badgeClass = report.safe_to_proceed ? "safe" : "danger";
  const statusText = report.safe_to_proceed ? "Low Risk" : `Caution (${report.risk_score}/100)`;
  let html = `<div class="card"><span class="badge ${badgeClass}">${statusText}</span> <small>(${sourceLabel})</small></div>`;
  for (const f of report.findings || []) {
    html += `<div class="card"><strong>${f.title}</strong><br/><span>${f.detail}</span></div>`;
  }
  resultsEl.innerHTML = html;
}

scanBtn.addEventListener("click", async () => {
  resultsEl.innerHTML = `<div class="card">Scanning page controls...</div>`;
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) return;

  chrome.tabs.sendMessage(tab.id, { type: "LENDGUARD_COLLECT_DOM" }, (payload) => {
    if (chrome.runtime.lastError || !payload) {
      resultsEl.innerHTML = `<div class="card">Cannot access DOM on this tab.</div>`;
      return;
    }
    chrome.runtime.sendMessage(
      { type: "LENDGUARD_SCAN_API", payload },
      (res) => {
        if (res?.ok && res.data) {
          renderReport(res.data, "FastAPI Backend");
        } else {
          renderReport(localFallbackScan(payload), "Offline Fallback");
        }
      }
    );
  });
});
