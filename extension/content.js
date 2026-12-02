// LendGuard AI Chrome Extension Content Script — DOM Dark-Pattern Collector

function collectLoanPageSignals() {
  const controls = [];
  const checkboxes = document.querySelectorAll('input[type="checkbox"], input[type="radio"]');

  checkboxes.forEach((input) => {
    const id = input.getAttribute("id");
    let labelText = "";
    if (id) {
      const labelEl = document.querySelector(`label[for="${CSS.escape(id)}"]`);
      if (labelEl) labelText = labelEl.innerText.trim();
    }
    if (!labelText && input.closest("label")) {
      labelText = input.closest("label").innerText.trim();
    }
    if (!labelText && input.parentElement) {
      labelText = input.parentElement.innerText.trim();
    }

    const style = window.getComputedStyle(input.parentElement || input);
    const fontSize = parseFloat(style.fontSize || "14");
    const hiddenOrSmall =
      style.opacity === "0" ||
      style.display === "none" ||
      fontSize < 10.5;

    controls.push({
      label: (labelText || input.name || "Unnamed checkbox").slice(0, 200),
      checked_by_default: Boolean(input.checked),
      element_type: input.type || "checkbox",
      hidden_or_small: hiddenOrSmall,
    });
  });

  const bodyText = (document.body?.innerText || "").slice(0, 4000);
  const requestedPermissions = [];
  const permKeywords = ["contacts", "sms", "call log", "gallery", "location"];
  permKeywords.forEach((kw) => {
    if (bodyText.toLowerCase().includes(kw)) {
      requestedPermissions.push(kw);
    }
  });

  return {
    page_url: window.location.href,
    page_title: document.title || "",
    visible_text_snippet: bodyText,
    form_controls: controls,
    requested_permissions: requestedPermissions,
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "LENDGUARD_COLLECT_DOM") {
    sendResponse(collectLoanPageSignals());
  }
  return true;
});
