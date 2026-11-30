/* VeritasGuard AI Frontend Controller */

const state = {
  mode: "text",
  selectedFile: null,
  selectedDemoImage: "",
  previewDataUrl: "",
  currentReport: null,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function switchMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".mode-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  document.querySelectorAll(".mode-pane").forEach((pane) => {
    pane.classList.toggle("active", pane.id === `pane-${mode}`);
  });
}

function switchReportTab(rtab) {
  document.querySelectorAll(".report-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.rtab === rtab);
  });
  document.querySelectorAll(".rtab-pane").forEach((pane) => {
    pane.classList.toggle("active", pane.id === `rtab-${rtab}`);
  });
}

function setImagePreview(dataUrl, fileName) {
  state.previewDataUrl = dataUrl;
  $("imagePreview").src = dataUrl;
  $("imageFileName").textContent = fileName;
  $("dropPlaceholder").classList.add("hidden");
  $("imagePreviewWrap").classList.remove("hidden");
}

function clearImageSelection() {
  state.selectedFile = null;
  state.selectedDemoImage = "";
  state.previewDataUrl = "";
  $("inputImage").value = "";
  $("imagePreview").src = "";
  $("dropPlaceholder").classList.remove("hidden");
  $("imagePreviewWrap").classList.add("hidden");
}

function handleFileChosen(file) {
  if (!file || !file.type.startsWith("image/")) return;
  state.selectedFile = file;
  state.selectedDemoImage = "";
  const reader = new FileReader();
  reader.onload = (ev) => setImagePreview(ev.target.result, file.name);
  reader.readAsDataURL(file);
}

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const pill = $("healthPill");
    const acc = data.model_metrics?.accuracy ? `${Math.round(data.model_metrics.accuracy * 100)}% CV Acc` : "Ready";
    const ocrOk = data.ocr?.windows_native_ocr || data.ocr?.tesseract_cli || data.ocr?.vision_llm_configured;
    pill.textContent = `AI: ${acc} · OCR: ${ocrOk ? "Active" : "Limited"} · Web: ${data.live_web_enabled ? "Live" : "Offline"}`;
    pill.classList.add("ready");
    if (data.model_metrics?.accuracy && $("heroCvAcc")) {
      $("heroCvAcc").textContent = `${(data.model_metrics.accuracy * 100).toFixed(1)}%`;
    }
    if (data.trusted_sources_counts && $("heroSourceCount")) {
      const c = data.trusted_sources_counts;
      const total = (c.fact_checkers || 0) + (c.tier1_wires_official || 0) + (c.tier2_established || 0);
      if (total > 0) $("heroSourceCount").textContent = `${total}+`;
    }
  } catch {
    $("healthPill").textContent = "Backend unreachable";
  }
}

async function loadDemos() {
  const res = await fetch("/api/demos");
  const data = await res.json();
  const list = $("demosList");
  list.innerHTML = "";
  (data.demos || []).forEach((demo) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "demo-btn";
    const pillCls = demo.expected === "REAL" ? "pill-real" : "pill-fake";
    btn.innerHTML = `<span>${escapeHtml(demo.title)}</span><span class="${pillCls}">${escapeHtml(demo.expected)}</span>`;
    btn.addEventListener("click", () => runDemo(demo));
    list.appendChild(btn);
  });
}

async function loadHistory() {
  const res = await fetch("/api/history");
  const data = await res.json();
  const list = $("historyList");
  const items = data.items || [];
  if (!items.length) {
    list.innerHTML = '<p class="muted-small">No previous checks yet.</p>';
    return;
  }
  list.innerHTML = "";
  items.forEach((it) => {
    const row = document.createElement("div");
    row.className = "history-item";
    const pillCls = it.verdict === "REAL" ? "pill-real" : "pill-fake";
    row.innerHTML = `
      <span class="history-title" title="${escapeHtml(it.extracted_title)}">${escapeHtml(it.extracted_title || it.input_type)}</span>
      <span class="${pillCls}">${escapeHtml(it.verdict)} ${Math.round(it.confidence)}%</span>
    `;
    row.addEventListener("click", async () => {
      const r = await fetch(`/api/history/${it.analysis_id}`);
      const full = await r.json();
      renderReport(full);
    });
    list.appendChild(row);
  });
}

function runDemo(demo) {
  clearImageSelection();
  $("inputText").value = "";
  $("inputUrl").value = "";
  $("imageCaption").value = "";

  switchMode(demo.mode);
  if (demo.mode === "text") {
    $("inputText").value = demo.text || "";
  } else if (demo.mode === "url") {
    $("inputUrl").value = demo.url || "";
  } else if (demo.mode === "whatsapp_image") {
    state.selectedDemoImage = demo.demo_image_name || "";
    $("imageCaption").value = demo.caption || "";
    setImagePreview(demo.image_preview_url, demo.demo_image_name);
  }
  startVerification();
}

function appendLiveStep(step) {
  const box = $("liveSteps");
  const row = document.createElement("div");
  row.className = "live-step";
  const badgeCls = step.status === "OK" ? "pill-real" : step.status === "WARN" ? "pill-warn" : "pill-fake";
  row.innerHTML = `
    <div>
      <div class="step-stage">${escapeHtml(step.stage)}</div>
      <div class="muted-small">${escapeHtml(step.summary)}</div>
    </div>
    <div style="text-align:right;">
      <span class="${badgeCls}">${escapeHtml(step.status)}</span>
      <div class="muted-small mt-6">${step.duration_ms} ms</div>
    </div>
  `;
  box.appendChild(row);
}

async function startVerification() {
  const fd = new FormData();
  if (state.mode === "text") {
    const t = $("inputText").value.trim();
    if (!t) return alert("Please enter news text or a WhatsApp forward message.");
    fd.append("text", t);
  } else if (state.mode === "url") {
    const u = $("inputUrl").value.trim();
    if (!u) return alert("Please enter a news URL.");
    fd.append("url", u);
  } else if (state.mode === "whatsapp_image") {
    if (!state.selectedFile && !state.selectedDemoImage) {
      return alert("Please upload, drop, or paste a WhatsApp screenshot image.");
    }
    if (state.selectedFile) fd.append("image", state.selectedFile);
    if (state.selectedDemoImage) fd.append("demo_image_name", state.selectedDemoImage);
    const cap = $("imageCaption").value.trim();
    if (cap) fd.append("text", cap);
  }

  $("emptyState").classList.add("hidden");
  $("reportContainer").classList.add("hidden");
  $("livePipelineBox").classList.remove("hidden");
  $("liveSteps").innerHTML = "";
  $("liveStatusText").textContent = "Verifying across reliable sources...";
  $("btnAnalyze").disabled = true;
  $("analyzeSpinner").classList.remove("hidden");
  $("btnAnalyzeLabel").textContent = "Investigating...";

  try {
    const response = await fetch("/api/analyze/stream", { method: "POST", body: fd });
    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.error || "Analysis failed");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";

      for (const block of blocks) {
        let evName = "message";
        let dataLine = "";
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) evName = line.slice(6).trim();
          if (line.startsWith("data:")) dataLine += line.slice(5).trim();
        }
        if (!dataLine) continue;
        const parsed = JSON.parse(dataLine);
        if (evName === "step") {
          appendLiveStep(parsed);
        } else if (evName === "complete") {
          $("liveStatusText").textContent = `Completed in ${parsed.total_duration_ms} ms`;
          renderReport(parsed);
          loadHistory();
        } else if (evName === "error") {
          throw new Error(parsed.error || "Pipeline error");
        }
      }
    }
  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    $("btnAnalyze").disabled = false;
    $("analyzeSpinner").classList.add("hidden");
    $("btnAnalyzeLabel").textContent = "Analyze, Debug & Verify";
  }
}

function renderReport(report) {
  state.currentReport = report;
  $("emptyState").classList.add("hidden");
  $("reportContainer").classList.remove("hidden");

  const isReal = report.verdict === "REAL";
  const hero = $("verdictHero");
  hero.classList.toggle("is-real", isReal);
  hero.classList.toggle("is-fake", !isReal);

  $("verdictBadge").textContent = report.verdict;
  $("verdictConfidence").textContent = `${Number(report.confidence).toFixed(1)}%`;
  $("confBarFill").style.width = `${Math.min(100, Math.max(5, report.confidence))}%`;
  $("verdictStatusBadge").textContent = report.verification_status;
  $("verdictInputType").textContent = report.input_type.toUpperCase();
  $("verdictDuration").textContent = `${report.total_duration_ms} ms`;
  $("verdictExplanation").textContent = report.summary_explanation;

  $("extractedTitle").textContent = report.extracted_title || "(No headline extracted)";
  $("extractedFullText").textContent = report.extracted_text || "(Empty)";

  // Claims
  const claimsList = $("claimsList");
  claimsList.innerHTML = "";
  (report.claims || []).forEach((c) => {
    const cls = c.verdict === "SUPPORTED" ? "pill-real" : c.verdict === "REFUTED" ? "pill-fake" : "pill-warn";
    const card = document.createElement("div");
    card.className = "claim-card";
    card.innerHTML = `
      <div class="claim-top">
        <span class="mono-badge">Claim #${c.claim_id}</span>
        <span class="${cls}">${escapeHtml(c.verdict)} (Supports: ${c.support_count} · Refutes: ${c.refute_count})</span>
      </div>
      <div>${escapeHtml(c.text)}</div>
      <div class="muted-small mt-6">Queries: ${(c.search_queries || []).map((q) => `<code>${escapeHtml(q)}</code>`).join(" · ")}</div>
    `;
    claimsList.appendChild(card);
  });

  // Web Evidence
  const evList = $("evidenceList");
  evList.innerHTML = "";
  const evs = report.evidence || [];
  if (!evs.length) {
    evList.innerHTML = '<div class="muted-box">No external web hits were returned (check Debug & Provider Telemetry tab to see live HTTP statuses).</div>';
  } else {
    evs.forEach((ev) => {
      const sCls = ev.stance === "SUPPORTS" ? "pill-real" : ev.stance === "REFUTES" ? "pill-fake" : "pill-warn";
      const card = document.createElement("div");
      card.className = "evidence-card";
      card.innerHTML = `
        <div class="ev-top">
          <div>
            <strong>${escapeHtml(ev.source_name)}</strong>
            <span class="muted-small">(${escapeHtml(ev.domain || ev.provider)})</span>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <span class="pill-tier">${escapeHtml(ev.trust_tier)}</span>
            <span class="${sCls}">${escapeHtml(ev.stance)} ${Math.round(ev.stance_confidence * 100)}%</span>
          </div>
        </div>
        <a class="ev-title" href="${escapeHtml(ev.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(ev.title)}</a>
        <p class="ev-snippet">${escapeHtml(ev.snippet || "No snippet available.")}</p>
        <div class="ev-reasons">Relevance: ${Math.round(ev.relevance_score * 100)}% · ${(ev.stance_reasons || []).map(escapeHtml).join(" | ")}</div>
      `;
      evList.appendChild(card);
    });
  }

  // Debug Trace & Provider Logs
  const dList = $("debugTraceList");
  dList.innerHTML = "";
  (report.debug_trace || []).forEach((step) => {
    const cls = step.status === "OK" ? "pill-real" : step.status === "WARN" ? "pill-warn" : "pill-fake";
    const card = document.createElement("div");
    card.className = "claim-card";
    card.innerHTML = `
      <div class="claim-top">
        <strong>${escapeHtml(step.stage)}</strong>
        <div><span class="${cls}">${escapeHtml(step.status)}</span> <span class="muted-small">${step.duration_ms} ms</span></div>
      </div>
      <div class="muted-small">${escapeHtml(step.summary)}</div>
      <details class="raw-details"><summary>Inspect stage JSON</summary><pre>${escapeHtml(JSON.stringify(step.details, null, 2))}</pre></details>
    `;
    dList.appendChild(card);
  });

  const logsBody = $("providerLogsBody");
  logsBody.innerHTML = "";
  (report.source_checks_log || []).forEach((log) => {
    const tr = document.createElement("tr");
    const stCls = log.status === "OK" ? "pill-real" : log.status === "NO_RESULTS" ? "pill-warn" : "pill-fake";
    tr.innerHTML = `
      <td><code>${escapeHtml(log.provider)}</code></td>
      <td><span class="${stCls}">${escapeHtml(log.status)}</span></td>
      <td>${log.hits ?? 0}</td>
      <td>${log.latency_ms ?? 0} ms</td>
      <td class="muted-small">${escapeHtml(log.query || log.error || "")}</td>
    `;
    logsBody.appendChild(tr);
  });

  // Image ELA & OCR Tab
  if (report.image_forensics) {
    $("noImageNote").classList.add("hidden");
    $("imageForensicsBody").classList.remove("hidden");
    const imf = report.image_forensics;
    const ocr = report.ocr_result || {};
    $("forensicOrigImg").src = state.previewDataUrl || "";
    $("forensicElaImg").src = imf.ela_heatmap_b64 ? `data:image/png;base64,${imf.ela_heatmap_b64}` : "";

    $("imageMetricsStrip").innerHTML = `
      <div class="metric-tile"><div class="m-k">Dimensions</div><div class="m-v">${imf.width}x${imf.height}</div></div>
      <div class="metric-tile"><div class="m-k">WhatsApp UI</div><div class="m-v">${imf.is_whatsapp_like ? "YES" : "NO"}</div></div>
      <div class="metric-tile"><div class="m-k">Forwarded Tag</div><div class="m-v">${imf.forwarded_many_times ? "MANY TIMES" : imf.forwarded_detected ? "YES" : "NO"}</div></div>
      <div class="metric-tile"><div class="m-k">ELA Mean / Max</div><div class="m-v">${imf.ela_mean_diff} / ${imf.ela_max_diff}</div></div>
      <div class="metric-tile"><div class="m-k">Tampering Risk</div><div class="m-v">${escapeHtml(imf.tampering_risk)}</div></div>
    `;

    const sigs = [...(imf.whatsapp_signals || []), ...(imf.exif_notes || []), ...(imf.qr_urls || []).map((u) => `QR Code URL: ${u}`)];
    $("waSignalsList").innerHTML = sigs.length ? sigs.map((s) => `<li>${escapeHtml(s)}</li>`).join("") : "<li>No suspicious image flags.</li>";
    $("ocrMetaSummary").textContent = `Backend: ${ocr.backend_used || "none"} · Confidence: ${Math.round((ocr.confidence || 0) * 100)}% · Noise stripped: ${(ocr.stripped_ui_noise || []).length} lines`;
    $("ocrCleanedText").textContent = ocr.cleaned_text || "(No text extracted)";
  } else {
    $("noImageNote").classList.remove("hidden");
    $("imageForensicsBody").classList.add("hidden");
  }

  // AI, Linguistics & URL Tab
  const bars = $("scoreBars");
  bars.innerHTML = "";
  const labelsMap = {
    web_verification: "Reliable Web Verification",
    ai_classifier: "AI NLP Ensemble",
    linguistic_credibility: "Linguistic Credibility",
    source_credibility: "Domain / Source Trust",
    image_authenticity: "Image Authenticity",
    overall_credibility_index: "Overall Credibility Index",
  };
  Object.entries(report.score_breakdown || {}).forEach(([k, v]) => {
    const row = document.createElement("div");
    row.className = "score-row";
    row.innerHTML = `
      <span>${labelsMap[k] || k}</span>
      <div class="score-track"><div class="score-fill" style="width:${Math.min(100, Math.max(0, v))}%"></div></div>
      <strong style="font-family:var(--mono);text-align:right;">${Number(v).toFixed(1)}%</strong>
    `;
    bars.appendChild(row);
  });

  const ai = report.ai_classifier || {};
  $("aiSummaryLine").textContent = `Model: ${ai.model_version || "-"} · P(REAL)=${Math.round((ai.real_probability || 0) * 100)}% · P(FAKE)=${Math.round((ai.fake_probability || 0) * 100)}%`;
  $("aiFakeTokens").innerHTML = (ai.top_fake_indicators || []).length
    ? ai.top_fake_indicators.map((t) => `<span class="token-chip pill-fake">${escapeHtml(t.token)} (+${t.weight})</span>`).join("")
    : '<span class="muted-small">None dominant</span>';
  $("aiRealTokens").innerHTML = (ai.top_real_indicators || []).length
    ? ai.top_real_indicators.map((t) => `<span class="token-chip pill-real">${escapeHtml(t.token)} (+${t.weight})</span>`).join("")
    : '<span class="muted-small">None dominant</span>';

  const ling = report.linguistic || {};
  const flags = [...(ling.red_flags || []), ...(ling.positive_signals || []).map((p) => `[Positive] ${p}`)];
  $("redFlagsList").innerHTML = flags.length ? flags.map((f) => `<li>${escapeHtml(f)}</li>`).join("") : "<li>No notable linguistic flags.</li>";
  const ents = ling.entities || {};
  $("entitiesBox").innerHTML = `<div class="muted-small"><strong>Entities:</strong> ${escapeHtml((ents.named_entities || []).join(", ") || "None")} | <strong>Numbers:</strong> ${escapeHtml((ents.numbers || []).join(", ") || "None")}</div>`;

  const sp = report.source_profile || {};
  if (sp.domain) {
    $("urlProfileCard").classList.remove("hidden");
    $("urlProfileDetails").innerHTML = `
      <div class="muted-small"><strong>Domain:</strong> ${escapeHtml(sp.domain)} · <strong>Tier:</strong> ${escapeHtml(sp.trust_tier)} · <strong>HTTPS:</strong> ${sp.is_https ? "Yes" : "No"} · <strong>Score:</strong> ${Math.round((sp.credibility_score || 0) * 100)}%</div>
      <div class="muted-small mt-6">${(sp.flags || []).map(escapeHtml).join(" · ")}</div>
    `;
  } else {
    $("urlProfileCard").classList.add("hidden");
  }

  const llm = report.llm_reasoning || {};
  if (llm.used) {
    $("llmCard").classList.remove("hidden");
    $("llmDetails").innerHTML = `<div><strong>${escapeHtml(llm.provider)} (${escapeHtml(llm.model)}):</strong> ${escapeHtml(llm.verdict)} (${llm.confidence}%) — ${escapeHtml(llm.reasoning)}</div>`;
  } else {
    $("llmCard").classList.add("hidden");
  }
}

function downloadFile(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

function buildMarkdownReport(r) {
  const lines = [
    `# VeritasGuard AI Investigation Report (${r.analysis_id})`,
    `- **Verdict:** **${r.verdict}** (${r.confidence}% confidence)`,
    `- **Verification Status:** ${r.verification_status}`,
    `- **Input Type:** ${r.input_type}`,
    `- **Summary:** ${r.summary_explanation}`,
    "",
    "## Extracted Headline / Text",
    r.extracted_text || "",
    "",
    "## Reliable Website Citations",
    ...(r.evidence || []).slice(0, 10).map((e) => `- [${e.stance}] [${e.trust_tier}] **${e.source_name}**: [${e.title}](${e.url})`),
  ];
  return lines.join("\n");
}

async function openSettingsModal() {
  const res = await fetch("/api/config");
  const cfg = await res.json();
  $("cfgLiveWeb").checked = !!cfg.enable_live_web_verification;
  $("cfgStrictMode").checked = !!cfg.strict_fact_check_mode;
  $("cfgTyposquat").checked = !!cfg.enable_typosquat_detection;
  $("cfgEla").checked = !!cfg.enable_image_ela_forensics;
  $("cfgTimeout").value = cfg.web_request_timeout_sec;
  $("cfgMaxClaims").value = cfg.max_atomic_claims;
  $("cfgOcrBackend").value = cfg.ocr_backend;
  $("cfgLlmProvider").value = cfg.llm_provider;
  $("cfgGeminiKey").value = cfg.gemini_api_key || "";
  $("cfgOpenaiKey").value = cfg.openai_api_key || "";
  $("cfgFactCheckKey").value = cfg.google_factcheck_api_key || "";
  $("cfgGeminiModel").value = cfg.gemini_model || "gemini-2.5-flash";
  $("wWeb").value = cfg.weight_web_verification;
  $("wAi").value = cfg.weight_ai_classifier;
  $("wLing").value = cfg.weight_linguistic_signals;
  $("wSrc").value = cfg.weight_source_forensics;
  $("wImg").value = cfg.weight_image_forensics;
  $("settingsModal").classList.remove("hidden");
}

async function openSourcesModal() {
  const res = await fetch("/api/sources");
  const s = await res.json();
  $("sourcesModalBody").innerHTML = `
    <p class="muted-small">VeritasGuard scores external evidence using this multi-tier source registry:</p>
    <h4>IFCN & Official Fact-Checkers</h4>
    <p class="code-box">${escapeHtml((s.fact_checkers || []).join(", "))}</p>
    <h4 class="mt-12">Tier-1 Official Institutions & Wire Agencies</h4>
    <p class="code-box">${escapeHtml((s.tier1_official_and_wires || []).join(", "))}</p>
    <h4 class="mt-12">Tier-2 Established News & Reference Portals</h4>
    <p class="code-box">${escapeHtml((s.tier2_established_news || []).join(", "))}</p>
    <h4 class="mt-12">Satire & Known Disinformation Domains</h4>
    <p class="code-box">${escapeHtml((s.satire_and_known_hoax || []).join(", "))}</p>
  `;
  $("sourcesModal").classList.remove("hidden");
}

// Event Bindings
document.querySelectorAll(".mode-tab").forEach((btn) => btn.addEventListener("click", () => switchMode(btn.dataset.mode)));
document.querySelectorAll(".hero-jump").forEach((btn) =>
  btn.addEventListener("click", () => {
    switchMode(btn.dataset.jumpMode);
    $("detector").scrollIntoView({ behavior: "smooth" });
  })
);
if ($("btnCopyCurl")) {
  $("btnCopyCurl").addEventListener("click", () => {
    navigator.clipboard?.writeText($("curlSnippet").textContent);
    $("btnCopyCurl").textContent = "Copied!";
    setTimeout(() => { $("btnCopyCurl").textContent = "Copy cURL"; }, 1500);
  });
}
if ($("btnCopyCli")) {
  $("btnCopyCli").addEventListener("click", () => {
    navigator.clipboard?.writeText($("cliSnippet").textContent);
    $("btnCopyCli").textContent = "Copied!";
    setTimeout(() => { $("btnCopyCli").textContent = "Copy CLI"; }, 1500);
  });
}
document.querySelectorAll(".report-tab").forEach((btn) => btn.addEventListener("click", () => switchReportTab(btn.dataset.rtab)));
document.querySelectorAll("[data-close]").forEach((btn) => btn.addEventListener("click", () => $(btn.dataset.close).classList.add("hidden")));

$("dropZone").addEventListener("click", (e) => {
  if (e.target.id === "btnClearImage") return;
  $("inputImage").click();
});
$("inputImage").addEventListener("change", (e) => handleFileChosen(e.target.files[0]));
$("btnClearImage").addEventListener("click", (e) => { e.stopPropagation(); clearImageSelection(); });

$("dropZone").addEventListener("dragover", (e) => { e.preventDefault(); $("dropZone").classList.add("dragover"); });
$("dropZone").addEventListener("dragleave", () => $("dropZone").classList.remove("dragover"));
$("dropZone").addEventListener("drop", (e) => {
  e.preventDefault();
  $("dropZone").classList.remove("dragover");
  if (e.dataTransfer.files?.length) handleFileChosen(e.dataTransfer.files[0]);
});

// Clipboard Ctrl+V screenshot paste anywhere when image mode or generally pasting image
document.addEventListener("paste", (e) => {
  const items = e.clipboardData?.items || [];
  for (const item of items) {
    if (item.type.startsWith("image/")) {
      switchMode("whatsapp_image");
      handleFileChosen(item.getAsFile());
      break;
    }
  }
});

$("verifyForm").addEventListener("submit", (e) => { e.preventDefault(); startVerification(); });
$("btnReset").addEventListener("click", () => {
  $("inputText").value = "";
  $("inputUrl").value = "";
  $("imageCaption").value = "";
  clearImageSelection();
});

$("btnClearHistory").addEventListener("click", async () => {
  await fetch("/api/history", { method: "DELETE" });
  loadHistory();
});

$("btnExportJson").addEventListener("click", () => {
  if (state.currentReport) downloadFile(`veritas-${state.currentReport.analysis_id}.json`, JSON.stringify(state.currentReport, null, 2), "application/json");
});
$("btnExportMd").addEventListener("click", () => {
  if (state.currentReport) downloadFile(`veritas-${state.currentReport.analysis_id}.md`, buildMarkdownReport(state.currentReport), "text/markdown");
});

$("btnSettings").addEventListener("click", openSettingsModal);
$("btnSources").addEventListener("click", openSourcesModal);

$("settingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    enable_live_web_verification: $("cfgLiveWeb").checked,
    strict_fact_check_mode: $("cfgStrictMode").checked,
    enable_typosquat_detection: $("cfgTyposquat").checked,
    enable_image_ela_forensics: $("cfgEla").checked,
    web_request_timeout_sec: Number($("cfgTimeout").value),
    max_atomic_claims: Number($("cfgMaxClaims").value),
    ocr_backend: $("cfgOcrBackend").value,
    llm_provider: $("cfgLlmProvider").value,
    gemini_api_key: $("cfgGeminiKey").value,
    openai_api_key: $("cfgOpenaiKey").value,
    google_factcheck_api_key: $("cfgFactCheckKey").value,
    gemini_model: $("cfgGeminiModel").value,
    weight_web_verification: Number($("wWeb").value),
    weight_ai_classifier: Number($("wAi").value),
    weight_linguistic_signals: Number($("wLing").value),
    weight_source_forensics: Number($("wSrc").value),
    weight_image_forensics: Number($("wImg").value),
  };
  await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  $("settingsModal").classList.add("hidden");
  loadHealth();
});

$("btnRetrainModel").addEventListener("click", async () => {
  $("btnRetrainModel").disabled = true;
  $("btnRetrainModel").textContent = "Training...";
  try {
    const res = await fetch("/api/retrain", { method: "POST" });
    const data = await res.json();
    alert(`Model retrained! 5-Fold CV Accuracy: ${(data.metrics.accuracy * 100).toFixed(1)}%, F1: ${(data.metrics.f1_fake * 100).toFixed(1)}%`);
    loadHealth();
  } finally {
    $("btnRetrainModel").disabled = false;
    $("btnRetrainModel").textContent = "Retrain AI Model";
  }
});

// Boot
loadHealth();
loadDemos();
loadHistory();
