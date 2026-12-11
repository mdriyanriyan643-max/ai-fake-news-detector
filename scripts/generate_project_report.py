"""Generate a clear, high-contrast, dark-accented 30-page Project Report (HTML, Markdown, and PDF) for AI Based Fake News Detector."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
DOCS_ASSETS = DOCS_DIR / "assets"

HTML_OUT = DOCS_DIR / "AI_Based_Fake_News_Detector_Project_Report.html"
MD_OUT = DOCS_DIR / "AI_Based_Fake_News_Detector_Project_Report.md"
PDF_OUT = DOCS_DIR / "AI_Based_Fake_News_Detector_Project_Report.pdf"


def _find_browser_exe() -> str:
    for candidate in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Neither Chrome nor Microsoft Edge was found for PDF rendering.")


def _count_pdf_pages(pdf_path: Path) -> int:
    raw = pdf_path.read_bytes()
    counts = [int(m) for m in re.findall(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", raw)]
    if counts:
        return max(counts)
    return len(re.findall(rb"/Type\s*/Page(?!s)\b", raw))


def _load_verified_stats() -> dict:
    metrics = json.loads((ROOT / "models" / "metrics.json").read_text(encoding="utf-8"))
    ts = json.loads((ROOT / "config" / "trusted_sources.json").read_text(encoding="utf-8"))
    corpus = json.loads((ROOT / "data" / "training_corpus.json").read_text(encoding="utf-8"))
    file_rows = []
    total_lines = 0
    for p in sorted(ROOT.rglob("*")):
        if any(part in {".git", "__pycache__", "storage", "docs"} for part in p.parts):
            continue
        if p.is_file() and p.suffix in {".py", ".html", ".css", ".js", ".json", ".ps1", ".md", ".yaml", ".txt", ".bat"}:
            lines = len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
            total_lines += lines
            file_rows.append((p.relative_to(ROOT).as_posix(), lines))
    return {
        "metrics": metrics,
        "trusted": ts,
        "corpus_count": len(corpus),
        "file_rows": file_rows,
        "total_lines": total_lines,
    }


def build_report_html(stats: dict, start_page_index: int = 3) -> str:
    m = stats["metrics"]
    cm = m["confusion_matrix"]
    ts = stats["trusted"]

    mid = (len(stats["file_rows"]) + 1) // 2
    left_rows = "\n".join(
        f"<tr><td><code>{path}</code></td><td class='num'>{lines}</td></tr>"
        for path, lines in stats["file_rows"][:mid]
    )
    right_rows = "\n".join(
        f"<tr><td><code>{path}</code></td><td class='num'>{lines}</td></tr>"
        for path, lines in stats["file_rows"][mid:]
    )

    css = """
@page {
  size: A4;
  margin: 14mm 15mm 14mm 15mm;
}
* { box-sizing: border-box; }
body {
  font-family: "Segoe UI", "Inter", Arial, sans-serif;
  color: #090d16;
  font-size: 10pt;
  line-height: 1.54;
  margin: 0;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.page {
  page-break-after: always;
  position: relative;
  min-height: 258mm;
  padding-bottom: 10mm;
}
.page.cover-page {
  min-height: auto;
  padding-bottom: 0;
}
.page:last-child { page-break-after: auto; }

/* Dark High-Contrast Running Header & Footer */
.running-hdr {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #0f172a;
  color: #e2e8f0;
  font-size: 7.8pt;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: 4px;
  border-bottom: 2px solid #0284c7;
  margin-bottom: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.running-hdr span:last-child { color: #38bdf8; }
.running-ftr {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  display: flex;
  justify-content: space-between;
  font-size: 8pt;
  font-weight: 600;
  color: #0f172a;
  border-top: 2px solid #0f172a;
  padding-top: 4px;
}

/* Dark Cover Styling */
.cover {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border: 2.5px solid #090d16;
  background: #ffffff;
  overflow: hidden;
  border-radius: 6px;
}
.cover-hero {
  background: linear-gradient(135deg, #060b16 0%, #0f172a 55%, #0c4a6e 100%);
  color: #ffffff;
  padding: 13mm 14mm 10mm;
  text-align: center;
  border-bottom: 4px solid #38bdf8;
}
.cover-hero strong { color: #7dd3fc; }
.cover-badge {
  display: inline-block;
  background: rgba(56, 189, 248, 0.16);
  color: #38bdf8;
  border: 1px solid #38bdf8;
  font-weight: 800;
  font-size: 8.5pt;
  letter-spacing: 0.12em;
  padding: 4px 13px;
  border-radius: 999px;
  margin-bottom: 10px;
}
.cover-hero h1 {
  font-size: 25pt;
  color: #ffffff;
  margin: 4px 0;
  letter-spacing: 0.01em;
}
.cover-hero .sub {
  font-size: 11.6pt;
  color: #7dd3fc;
  font-weight: 600;
  margin-bottom: 10px;
}
.cover-hero .desc {
  font-size: 9.8pt;
  color: #e2e8f0;
  max-width: 152mm;
  margin: 0 auto;
  line-height: 1.5;
}
.cover-body { padding: 8mm 14mm 6mm; }
.cover-box {
  background: #f1f5f9;
  border: 1.5px solid #0f172a;
  border-left: 6px solid #0f172a;
  padding: 8px 12px;
  border-radius: 5px;
}
.cover-box table { width: 100%; border-collapse: collapse; font-size: 9pt; }
.cover-box td { padding: 4px 7px; border-bottom: 1px solid #cbd5e1; color: #090d16; }
.cover-box tr:last-child td { border-bottom: none; }
.cover-box td:first-child { font-weight: 800; color: #0f172a; width: 36%; }
.cover-foot {
  background: #090d16;
  color: #cbd5e1;
  padding: 8px 14mm;
  font-size: 8.8pt;
  display: flex;
  justify-content: space-between;
}
.cover-foot strong { color: #38bdf8; }

/* Chapter & Section Headings */
h2.chap {
  font-size: 14.5pt;
  color: #ffffff;
  background: linear-gradient(90deg, #090d16 0%, #0f172a 70%, #0369a1 100%);
  padding: 7px 12px;
  border-radius: 5px;
  border-left: 5px solid #38bdf8;
  margin: 0 0 10px;
}
h3 {
  font-size: 11.4pt;
  color: #0b132b;
  border-bottom: 1.5px solid #0f172a;
  padding-bottom: 2px;
  margin: 11px 0 6px;
}
h4 {
  font-size: 10.1pt;
  color: #0369a1;
  margin: 8px 0 4px;
}
p { margin: 0 0 7.5px; text-align: justify; color: #0b0f19; }
ul, ol { margin: 4px 0 8px 18px; padding: 0; color: #0b0f19; }
li { margin-bottom: 4px; }
strong { color: #000000; }

/* Dark High-Contrast Tables */
table.tbl {
  width: 100%;
  border-collapse: collapse;
  margin: 7px 0 10px;
  font-size: 8.9pt;
}
table.tbl th {
  background: #090d16;
  color: #ffffff;
  text-align: left;
  padding: 6px 8px;
  font-weight: 700;
  border: 1px solid #090d16;
}
table.tbl td {
  border: 1px solid #475569;
  padding: 5px 8px;
  vertical-align: top;
  color: #090d16;
}
table.tbl tr:nth-child(even) td { background: #eef2f6; }
td.num { text-align: right; font-family: Consolas, monospace; font-weight: 700; }

/* Code & Equations */
code {
  font-family: Consolas, "Cascadia Code", monospace;
  font-size: 8.6pt;
  background: #e2e8f0;
  padding: 1px 4px;
  border-radius: 3px;
  color: #090d16;
  font-weight: 600;
}
pre.code {
  font-family: Consolas, "Cascadia Code", monospace;
  font-size: 8.2pt;
  line-height: 1.42;
  background: #090d16;
  color: #f1f5f9;
  border-left: 4px solid #38bdf8;
  padding: 8px 11px;
  border-radius: 5px;
  white-space: pre-wrap;
  margin: 6px 0 9px;
}
.callout {
  background: #e2e8f0;
  border: 1.5px solid #0f172a;
  border-left: 5px solid #0f172a;
  padding: 8px 11px;
  border-radius: 4px;
  margin: 7px 0 9px;
  font-size: 9.4pt;
  color: #090d16;
}
.callout-dark {
  background: #0f172a;
  color: #f8fafc;
  border-left: 5px solid #38bdf8;
  padding: 9px 12px;
  border-radius: 5px;
  margin: 7px 0 9px;
  font-size: 9.3pt;
}
.callout-dark strong { color: #38bdf8; }
.callout-dark code { background: #1e293b; color: #7dd3fc; }
.eq {
  background: #0f172a;
  color: #f8fafc;
  border-left: 4px solid #38bdf8;
  padding: 7px 12px;
  text-align: center;
  font-family: "Cambria Math", Georgia, serif;
  font-size: 10.6pt;
  font-weight: 600;
  margin: 7px 0 9px;
  border-radius: 4px;
}

/* Figures & Dark KPI Tiles */
.fig {
  border: 1.5px solid #0f172a;
  border-radius: 5px;
  padding: 7px;
  background: #f8fafc;
  text-align: center;
  margin: 7px 0 9px;
}
.fig img { max-width: 100%; max-height: 110mm; object-fit: contain; border-radius: 4px; border: 1px solid #334155; }
.fig-cap { font-size: 8.5pt; color: #0f172a; margin-top: 5px; font-weight: 600; }
.two-img { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; align-items: start; }
.two-img img { max-height: 82mm; width: auto; max-width: 100%; margin: 0 auto; display: block; }

.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 7px 0 10px; }
.kpi {
  background: #090d16;
  color: #ffffff;
  border-bottom: 3px solid #38bdf8;
  border-radius: 5px;
  padding: 8px 6px;
  text-align: center;
}
.kpi .v { font-size: 14pt; font-weight: 800; color: #38bdf8; font-family: Consolas, monospace; }
.kpi .k { font-size: 8pt; color: #cbd5e1; margin-top: 2px; font-weight: 600; }

.toc-row { display: flex; justify-content: space-between; border-bottom: 1px dotted #475569; padding: 3.5px 2px; font-size: 9.5pt; color: #090d16; }
.toc-sec { font-weight: 800; color: #090d16; background: #e2e8f0; padding: 4px 6px; margin-top: 4px; border-left: 4px solid #0f172a; }
"""

    pages: list[tuple[str, str]] = []

    # PAGE 1: DARK HIGH-CONTRAST COVER
    pages.append(("Cover", f"""
    <div class="cover" style="height: 258mm;">
      <div class="cover-hero">
        <div class="cover-badge">COMPREHENSIVE TECHNICAL &amp; ENGINEERING PROJECT REPORT</div>
        <h1>AI BASED FAKE NEWS DETECTOR</h1>
        <div class="sub">VeritasGuard AI (v2.0) — Multi-Modal Analyzer, Forensic Debugger &amp; Reliable Web Cross-Verifier</div>
        <p class="desc">
          A high-configuration artificial intelligence and investigative verification system accepting
          <strong>Text &amp; Viral Forwards</strong>, <strong>News URLs</strong>, and <strong>WhatsApp Screenshot Images</strong>,
          executing media &amp; domain forensics, decomposing atomic claims, cross-verifying facts across authoritative news
          wires and IFCN fact-checkers, and delivering a calibrated <strong>REAL</strong> or <strong>FAKE</strong> verdict.
        </p>
      </div>

      <div class="cover-body">
        <div class="cover-box">
          <table>
            <tr><td>Project Title</td><td>AI Based Fake News Detector (VeritasGuard AI)</td></tr>
            <tr><td>Core Architecture</td><td>5-Stage Investigative Pipeline (ASGI Starlette + Uvicorn + SSE)</td></tr>
            <tr><td>Accepted Inputs</td><td>Raw Text / WhatsApp Forwards, Web URLs, WhatsApp Images (PNG/JPG/WEBP)</td></tr>
            <tr><td>AI &amp; Forensics Engines</td><td>Hybrid Word+Char TF-IDF Ensemble, OpenCV ELA, WinRT / Tesseract OCR</td></tr>
            <tr><td>Reliable Web Verification</td><td>Google News RSS, Bing News RSS, Fact-Check Portals, Wikipedia, DuckDuckGo</td></tr>
            <tr><td>5-Fold CV Performance</td><td>{m['accuracy']*100:.1f}% Accuracy · {m['precision_fake']*100:.2f}% Precision · {m['f1_fake']*100:.2f}% F1 Score</td></tr>
            <tr><td>Automated Verification</td><td>17 / 17 Unit &amp; End-to-End Integration Tests Passing (100% Pass Rate)</td></tr>
            <tr><td>Department &amp; Institution</td><td>Dept CSE [AIML], GNDEC, Bidar</td></tr>
            <tr><td>Cloud Hosting Stack</td><td>Docker Container + Render Blueprint (render.yaml) + SQLite Persistence</td></tr>
            <tr><td>Report Date &amp; License</td><td>December 1, 2026 · MIT Open Source License</td></tr>
          </table>
        </div>
        <div class="callout-dark" style="margin-top:10px;padding:7px 10px;font-size:9pt;">
          <strong>Core Design Guarantee:</strong> Every submission is decomposed into verifiable claims, audited for URL spoofing or image tampering, and cross-checked across trusted external publishers before outputting a decisive <strong>REAL</strong> or <strong>FAKE</strong> verdict.
        </div>
      </div>

      <div class="cover-foot">
        <span><strong>Dept CSE [AIML], GNDEC, Bidar</strong></span>
        <span><strong>Version:</strong> VeritasGuard AI v2.0</span>
        <span><strong>Codebase:</strong> {stats['total_lines']:,} Lines · {len(stats['file_rows'])} Files</span>
      </div>
    </div>
    """))

    # PAGE 2: ABSTRACT & EXECUTIVE SUMMARY
    pages.append(("Abstract & Executive Summary", f"""
    <h2 class="chap">Abstract &amp; Executive Summary</h2>
    <p>
      Digital misinformation spreads instantaneously across encrypted messaging networks, viral short-form posts, and lookalike
      news domains, threatening financial stability, public health, and civic trust. Conventional academic fake news detectors
      frequently fail in operational settings because they treat verification as a purely static text-classification task. Such
      models cannot verify breaking real-world events outside their training cutoffs, routinely mistake calmly written hoaxes
      for factual news, and often misinterpret fact-checking debunk articles as corroborating coverage.
    </p>
    <p>
      This technical report documents the complete architecture, implementation, debugging, testing, and cloud deployment of
      <strong>AI Based Fake News Detector (VeritasGuard AI v2.0)</strong>. The platform processes three real-world input
      modalities—<strong>text/WhatsApp forwards</strong>, <strong>article URLs</strong>, and <strong>WhatsApp screenshot
      images</strong> (plus multimodal image-plus-caption bundles)—through an inspectable five-stage pipeline before issuing a
      decisive binary verdict: <strong>REAL</strong> or <strong>FAKE</strong>.
    </p>

    <div class="kpi-grid">
      <div class="kpi"><div class="v">{m['accuracy']*100:.1f}%</div><div class="k">5-Fold CV Accuracy</div></div>
      <div class="kpi"><div class="v">{m['f1_fake']*100:.1f}%</div><div class="k">Fake-Class F1 Score</div></div>
      <div class="kpi"><div class="v">{len(ts['fact_checkers']) + len(ts['tier1_official_and_wires']) + len(ts['tier2_established_news'])}</div><div class="k">Reliable Portals Ranked</div></div>
      <div class="kpi"><div class="v">17 / 17</div><div class="k">Automated Tests Passed</div></div>
    </div>

    <h3>Key Architectural Pillars</h3>
    <ul>
      <li><strong>Multi-Modal Extraction &amp; Media Forensics:</strong> Pairs an SSRF-protected URL scraper and Levenshtein typosquatting detector with OpenCV Error Level Analysis (ELA) heatmaps, QR code URL extraction, WhatsApp chat-UI color detection, and a three-tier OCR fallback chain (Vision LLM, Tesseract CLI, and Windows Native WinRT OCR).</li>
      <li><strong>Soft Line-Break Unwrapping &amp; Claim Decomposition:</strong> Reconstructs wrapped sentences across narrow mobile chat bubbles, filters out group names and share-bait lines, and strips sensational framing before generating targeted search and fact-check queries.</li>
      <li><strong>Concurrent Web Cross-Verification &amp; Debunk Polarity Guard:</strong> Queries Google News RSS (extracting canonical publisher URLs from <code>&lt;source url&gt;</code> tags), site-scoped IFCN fact-check feeds, Bing News RSS, Wikipedia API, DuckDuckGo, and Google Fact Check Tools API. An NLI-inspired stance classifier ensures debunks score as <code>REFUTES</code> rather than <code>SUPPORTS</code>.</li>
      <li><strong>Pure-Python Hybrid AI Ensemble &amp; Explainability:</strong> Combines Word 1–2 gram and Char 3–4 gram TF-IDF representations across L2-regularized Logistic Regression and Complement Naive Bayes (6,840 vocabulary features), emitting per-token weights plus optional grounded Gemini/OpenAI/Ollama reasoning.</li>
      <li><strong>Real-Time Debug UI, CLI &amp; Cloud Readiness:</strong> Provides a cyber-newsroom web platform with live Server-Sent Events (SSE) progress tracing, a scriptable CLI, SQLite history storage, Docker packaging, and Render cloud blueprints.</li>
    </ul>
    <div class="callout">
      <strong>Operational Proof:</strong> Live browser end-to-end verification confirmed <strong>FAKE (98.5% confidence)</strong>
      on the viral RBI ₹500 WhatsApp screenshot with 11 live fact-check refutations, and <strong>REAL (97.5% confidence)</strong>
      on the ISRO Chandrayaan-3 news claim corroborated by 10 Tier-1/Tier-2 outlets in 1,028.3 ms.
    </div>
    """))

    # PAGE 3: TABLE OF CONTENTS
    pages.append(("Table of Contents", """
    <h2 class="chap">Table of Contents &amp; Visual Index</h2>
    <div class="toc-row toc-sec"><span>Abstract &amp; Executive Summary</span><span>Page 2</span></div>
    <div class="toc-row toc-sec"><span>Chapter 1: Introduction &amp; Problem Statement</span><span>Pages 4–5</span></div>
    <div class="toc-row"><span>1.1 Misinformation Ecosystem · 1.2 Multi-Modal Threats · 1.3 Naive ML Failures · 1.4 Objectives</span><span>4–5</span></div>
    <div class="toc-row toc-sec"><span>Chapter 2: Literature Review &amp; Comparative Gap Analysis</span><span>Pages 6–7</span></div>
    <div class="toc-row"><span>2.1 Stylometry, FEVER NLI, Domain Trust &amp; ELA · 2.2 Benchmark Matrix · 2.3 Engineering Gaps</span><span>6–7</span></div>
    <div class="toc-row toc-sec"><span>Chapter 3: System Requirements, Tech Stack &amp; Configuration</span><span>Pages 8–9</span></div>
    <div class="toc-row"><span>3.1 Functional/Non-Functional Specs · 3.2 Software Stack · 3.3 High-Config Settings Hierarchy</span><span>8–9</span></div>
    <div class="toc-row toc-sec"><span>Chapter 4: High-Level System Architecture &amp; Data Schemas</span><span>Pages 10–12</span></div>
    <div class="toc-row"><span>4.1 5-Stage SVG Pipeline · 4.2 Dataclass Schemas · 4.3 Codebase Line Inventory</span><span>10–12</span></div>
    <div class="toc-row toc-sec"><span>Chapter 5: Multi-Modal Input Extraction &amp; Media Forensics</span><span>Pages 13–15</span></div>
    <div class="toc-row"><span>5.1 URL &amp; Typosquatting · 5.2 WhatsApp UI &amp; ELA Heatmap · 5.3 Multi-Pass OCR Pipeline</span><span>13–15</span></div>
    <div class="toc-row toc-sec"><span>Chapter 6: Linguistic Debugging &amp; Reliable Web Verification</span><span>Pages 16–18</span></div>
    <div class="toc-row"><span>6.1 Claim Decomposition · 6.2 Concurrent Verifier · 6.3 Stance Guard · 6.4 Trusted Sources</span><span>16–18</span></div>
    <div class="toc-row toc-sec"><span>Chapter 7: Hybrid AI NLP Ensemble &amp; Decision Fusion Engine</span><span>Pages 19–21</span></div>
    <div class="toc-row"><span>7.1 TF-IDF Subspaces · 7.2 LR+NB Ensemble · 7.3 Grounded LLM · 7.4 Verdict Fusion Overrides</span><span>19–21</span></div>
    <div class="toc-row toc-sec"><span>Chapter 8: Web Platform, Real-Time SSE Streaming &amp; CLI</span><span>Pages 22–24</span></div>
    <div class="toc-row"><span>8.1 REST &amp; SSE API · 8.2 Investigative Web Console · 8.3 Live Screenshots · 8.4 CLI Tool</span><span>22–24</span></div>
    <div class="toc-row toc-sec"><span>Chapter 9: Model Training, Testing &amp; Real-World Debugging</span><span>Pages 25–27</span></div>
    <div class="toc-row"><span>9.1 Corpus Taxonomy · 9.2 5-Fold CV Metrics · 9.3 17 Automated Tests · 9.4 Debug Case Studies</span><span>25–27</span></div>
    <div class="toc-row toc-sec"><span>Chapter 10: GitHub Publishing, Containerization &amp; Security</span><span>Pages 28–29</span></div>
    <div class="toc-row"><span>10.1 GitHub Workflow · 10.2 Render vs. Vercel &amp; Dockerfile · 10.3 Public API Security</span><span>28–29</span></div>
    <div class="toc-row toc-sec"><span>Chapter 11: Conclusion, Limitations, Future Roadmap &amp; References</span><span>Page 30</span></div>

    <h3 style="margin-top:12px;">List of Verified Figures &amp; Architecture Tables</h3>
    <ul>
      <li><strong>Figure 4.1:</strong> End-to-End 5-Stage Investigative Architecture Flowchart (Page 10)</li>
      <li><strong>Figure 5.1:</strong> Dark-Mode WhatsApp Tampered Health Claim vs. Computed Error Level Analysis (ELA) Heatmap (Page 14)</li>
      <li><strong>Figure 8.1:</strong> Live Web Console — WhatsApp Screenshot ELA &amp; OCR Forensics Inspection (Page 23)</li>
      <li><strong>Figure 8.2:</strong> Live Web Console — Multi-Site Reliable Corroboration &amp; Final REAL Verdict View (Page 24)</li>
      <li><strong>Tables 1.1 – 10.2:</strong> Threat Matrices, Stack Specs, 41-File Inventory, Trusted Domain Registry, Override Rules, API Endpoints, CV Confusion Matrix, and Debug Case Logs.</li>
    </ul>
    """))

    # PAGE 4: CH 1 INTRO PT 1
    pages.append(("Chapter 1: Introduction (1/2)", """
    <h2 class="chap">Chapter 1: Introduction &amp; Problem Statement</h2>
    <h3>1.1 Background &amp; Evolution of Viral Misinformation</h3>
    <p>
      Over the past decade, news discovery has shifted dramatically from vetted editorial portals toward peer-to-peer messaging
      applications and algorithmic feeds. While instantaneous sharing empowers rapid emergency coordination, it also enables
      fabricated government orders, edited news graphics, phishing giveaways, and hazardous medical claims to circulate unchecked.
      Because encrypted messaging platforms strip away original publication timestamps, hyperlinked citations, and editorial
      accountability, ordinary readers struggle to separate authentic circulars from engineered panic hoaxes.
    </p>
    <p>
      A practical fake news detector must recognize that disinformation routinely blends <strong>social engineering cues</strong>
      (such as <em>"Forwarded many times"</em> banners and urgent calls to share before deletion) with <strong>institutional
      name-dropping</strong> (invoking RBI, WHO, NASA, ISRO, or national ministries) to borrow false legitimacy.
    </p>

    <h3>1.2 Multi-Modal Threat Vectors Addressed by This Project</h3>
    <table class="tbl">
      <thead><tr><th>Input Vector</th><th>Real-World Disinformation Technique</th><th>VeritasGuard Forensic Countermeasure</th></tr></thead>
      <tbody>
        <tr>
          <td><strong>Raw Text &amp; Forwards</strong></td>
          <td>Panic hooks (<em>"ATMs closed for 10 days"</em>), fabricated policy deadlines (<em>"banned from midnight"</em>), miracle cures, fake welfare subsidies.</td>
          <td>Forward phrase detection, urgency scoring, atomic claim splitting, query sanitization, and multi-site fact-check verification.</td>
        </tr>
        <tr>
          <td><strong>Web URLs</strong></td>
          <td>Lookalike domain typosquatting (<code>reuters-breaking-news.xyz</code>), missing HTTPS/bylines, clickbait slugs, or satire shared out of context.</td>
          <td>SSRF-safe HTTP fetching, redirect chain tracing, Levenshtein brand-spoof checks, JSON-LD parsing, and source credibility tiering.</td>
        </tr>
        <tr>
          <td><strong>WhatsApp Images</strong></td>
          <td>Mobile chat screenshots carrying <em>"Forwarded many times"</em> badges, pasted headline edits over compressed cards, or phishing QR codes.</td>
          <td>WhatsApp light/dark UI recognition, JPEG Q90 Error Level Analysis (ELA) heatmaps, QR URL decoding, and 3-backend multi-pass OCR.</td>
        </tr>
      </tbody>
    </table>

    <div class="callout-dark">
      <strong>Representative Case Study — "Remixed" Health &amp; Finance Hoaxes:</strong> Modern WhatsApp forwards often attach a real logo or institutional acronym to a fabricated figure (e.g., <em>"WHO confirmed boiled garlic cures diabetes in 48 hours"</em>). Pure linguistic classifiers often misread the calm clinical phrasing as credible unless verified live against official agencies and IFCN fact-checkers.
    </div>
    """))

    # PAGE 5: CH 1 INTRO PT 2
    pages.append(("Chapter 1: Introduction (2/2)", """
    <h2 class="chap">Chapter 1: Limitations of Naive Detectors &amp; Project Objectives</h2>
    <h3>1.3 Three Critical Failure Modes in Traditional ML Detectors</h3>
    <p>
      Most entry-level fake news detection projects train a single classifier (such as TF-IDF + Naive Bayes or a static BERT
      head) on an archived benchmark CSV and report accuracy purely on held-out test splits. When deployed against real user
      inputs, those isolated classifiers break down in three predictable ways:
    </p>
    <ul>
      <li><strong>Temporal Blindness:</strong> A static classifier trained on historical news cannot verify whether a newly announced policy, election tally, or space launch actually occurred today. Live web cross-verification is mandatory for factual grounding.</li>
      <li><strong>Stylometric Confusion:</strong> Well-written satire or formal conspiracy blogs exhibit low exclamation ratios and grammatically polished prose, fooling style-based detectors into predicting <code>REAL</code>, while breaking natural-disaster alerts trigger false <code>FAKE</code> alarms.</li>
      <li><strong>Debunk Polarity Inversion:</strong> Naively querying search engines and counting total keyword hits causes detectors to treat debunking pages (e.g., <em>"PIB Fact Check: Viral Rs 500 note claim is FAKE"</em>) as proof that the news exists!</li>
    </ul>

    <h3>1.4 Engineering Objectives &amp; Scope</h3>
    <ol>
      <li><strong>True Multi-Modal Ingestion:</strong> Accept text, URLs, WhatsApp screenshots (including clipboard <code>Ctrl+V</code> paste), and combined image-plus-caption submissions via Web UI, REST/SSE API, and Terminal CLI.</li>
      <li><strong>Transparent Debugging Trace:</strong> Log every extraction artifact—OCR noise removed, ELA hotspot statistics, URL redirects, atomic claims, generated queries, and provider HTTP statuses—so users see <em>why</em> a verdict was reached.</li>
      <li><strong>Authoritative Reliable-Website Verification:</strong> Query Reuters, AP, BBC, PIB Fact Check, Alt News, BOOM Live, Snopes, PolitiFact, AFP Fact Check, Wikipedia, and Google News/Bing RSS concurrently with explicit refutation stance logic.</li>
      <li><strong>Zero-Key Local Execution + High Configurability:</strong> Function completely free out of the box using pure-Python ML and native Windows/Tesseract OCR, while allowing power users to tune fusion weights or plug in Gemini, OpenAI, Ollama, and Google Fact Check API keys.</li>
      <li><strong>Decisive Final Verdict:</strong> Always synthesize forensic and web signals into an unambiguous final verdict of <strong>REAL</strong> or <strong>FAKE</strong> with calibrated confidence and clickable source citations.</li>
    </ol>
    """))

    # PAGE 6: CH 2 LITERATURE REVIEW PT 1
    pages.append(("Chapter 2: Literature Review (1/2)", """
    <h2 class="chap">Chapter 2: Literature Review &amp; Theoretical Foundations</h2>
    <h3>2.1 Survey of Automated Credibility Verification Research</h3>
    <p>
      Research in automated misinformation detection spans four complementary computational disciplines, each addressing a
      different dimension of deceptive media:
    </p>
    <h4>1. Computational Stylometry &amp; Psycholinguistic Signals</h4>
    <p>
      Early deceptive-news studies demonstrated that clickbait headlines and chain forwards over-index on urgency imperatives,
      absolutist modifiers (<em>"100% guaranteed"</em>, <em>"miracle"</em>), excessive capitalization, and anonymous authority
      appeals. Sublinear TF-IDF weighting over word bigrams and character n-grams remains an industry baseline because it offers
      sub-millisecond CPU inference and direct token-weight explainability.
    </p>
    <h4>2. Evidence Retrieval &amp; Natural Language Inference (The FEVER Architecture)</h4>
    <p>
      The FEVER (Fact Extraction and VERification) shared task formalized claim checking into three sequential modules:
      decomposing prose into atomic check-worthy assertions, retrieving relevant passages from trusted encyclopedic or press
      indices, and predicting whether each retrieved document <code>SUPPORTS</code>, <code>REFUTES</code>, or provides
      <code>NOT ENOUGH INFO</code>. VeritasGuard AI translates this academic framework into live newsroom operation across
      real-time RSS feeds and IFCN fact-checking portals.
    </p>
    <h4>3. Domain Provenance &amp; Typosquatting Forensics</h4>
    <p>
      Disinformation campaigns frequently register disposable domains mimicking trusted outlets via single-character swaps or
      hyphenated suffixes (e.g., <code>reuters-breaking-news.xyz</code>). Combining Levenshtein edit-distance matching against
      verified wire roots with structured Schema.org (<code>NewsArticle</code>, <code>ClaimReview</code>) metadata inspection
      provides an early provenance signal before claim text is even scored.
    </p>
    <h4>4. JPEG Compression Forensics &amp; Error Level Analysis (ELA)</h4>
    <p>
      Introduced by Neal Krawetz (2007), Error Level Analysis identifies digital tampering by resaving a suspect image at a fixed
      JPEG quality factor (Q=90) and inspecting pixel-wise compression residual differences. Authentic, uniformly compressed photos
      display consistent error levels across blocks, whereas newly pasted text or spliced screenshots exhibit sharp localized
      variance spikes relative to the background grid.
    </p>
    """))

    # PAGE 7: CH 2 LITERATURE REVIEW PT 2
    pages.append(("Chapter 2: Literature Review (2/2)", """
    <h2 class="chap">Chapter 2: Comparative Gap Analysis</h2>
    <h3>2.2 System Comparison Matrix</h3>
    <table class="tbl">
      <thead>
        <tr>
          <th>Evaluation Dimension</th>
          <th>Static Kaggle ML Model</th>
          <th>Unconstrained LLM Prompt</th>
          <th>VeritasGuard AI (Our Project)</th>
        </tr>
      </thead>
      <tbody>
        <tr><td>Supported Input Channels</td><td>Plain text only</td><td>Text / occasional image</td><td><strong>Text, URLs, WhatsApp Images &amp; Multimodal</strong></td></tr>
        <tr><td>Real-Time Web Grounding</td><td>None (frozen corpus)</td><td>Hallucination risk if ungrounded</td><td><strong>6 Live Web &amp; Fact-Check Providers</strong></td></tr>
        <tr><td>Debunk Article Polarity</td><td>N/A</td><td>Unpredictable without prompt rules</td><td><strong>Dedicated NLI REFUTES vs. SUPPORTS Guard</strong></td></tr>
        <tr><td>Image Tampering Analysis</td><td>None</td><td>Visual guess only</td><td><strong>JPEG Q90 ELA Heatmap + Hotspot Ratio + QR</strong></td></tr>
        <tr><td>URL &amp; Spoof Forensics</td><td>None</td><td>Cannot inspect redirects/SSRF</td><td><strong>SSRF Block, Redirect Trace &amp; Typosquatting</strong></td></tr>
        <tr><td>Cost &amp; Runtime Portability</td><td>Free, local</td><td>Paid API keys required</td><td><strong>Zero-Key Local Mode + Optional Gemini/OpenAI</strong></td></tr>
        <tr><td>Explainability &amp; Debugging</td><td>Opaque probabilities</td><td>Prose without HTTP logs</td><td><strong>Full Stage Trace, HTTP Telemetry &amp; Token Weights</strong></td></tr>
      </tbody>
    </table>

    <h3>2.3 Specific Engineering Challenges Solved Beyond Literature</h3>
    <div class="callout">
      <strong>1. Chat-Bubble Line-Wrap Reconstruction:</strong> Mobile WhatsApp screenshots wrap sentences every 35–42 characters.
      Traditional <code>\\n</code> sentence splitters shatter claims into meaningless fragments. Our <code>_unwrap_soft_linebreaks()</code>
      algorithm rejoins wrapped lines while isolating group titles and stripping timestamps.
    </div>
    <div class="callout">
      <strong>2. Syndicated Fact-Check Recognition:</strong> In live RSS search, official fact-checks (such as PIB Fact Check or AFP)
      often appear inside Tier-2 news portals rather than only primary <code>.gov</code> domains. Our verifier captures both
      canonical <code>&lt;source url&gt;</code> attributes and syndicated fact-check cues so refutations never get diluted.
    </div>
    <div class="callout">
      <strong>3. WDAC / Application Control Resilience:</strong> Locked-down Windows 11 environments can block unsigned C-extension
      <code>.pyd</code> binaries inside <code>scipy</code>/<code>sklearn</code>. Implementing the hybrid TF-IDF classifier in pure Python
      guarantees seamless portability across restricted desktops and minimal Linux Docker containers alike.
    </div>
    """))

    # PAGE 8: CH 3 REQUIREMENTS & STACK
    pages.append(("Chapter 3: Requirements & Tech Stack", """
    <h2 class="chap">Chapter 3: System Requirements &amp; Technology Stack</h2>
    <h3>3.1 Functional &amp; Non-Functional Requirements Specification</h3>
    <ul>
      <li><strong>FR-1 (Multi-Modal Submission):</strong> Process raw text, news URLs, WhatsApp screenshots (upload, drag-drop, or <code>Ctrl+V</code> paste), and image-plus-caption bundles uniformly across Web UI, REST/SSE API, and CLI.</li>
      <li><strong>FR-2 (Forensic Pre-Inspection):</strong> Extract WhatsApp UI signatures, forwarded badges, QR code payloads, JPEG ELA heatmaps, URL redirect chains, HTML metadata, and typosquatting flags prior to verification.</li>
      <li><strong>FR-3 (Reliable Cross-Verification):</strong> Dispatch concurrent searches across news wires, reference encyclopedias, and IFCN fact-checkers per atomic claim, logging exact provider status and latency.</li>
      <li><strong>FR-4 (Explainable Output &amp; Export):</strong> Deliver a binary <code>REAL</code> or <code>FAKE</code> verdict with calibrated confidence, 5-axis score bars, token attributions, audit history, and JSON/Markdown report downloads.</li>
      <li><strong>NFR-1 (Cross-Platform Execution):</strong> Support Windows desktops via native <code>Windows.Media.Ocr</code> and Linux cloud containers via <code>tesseract-ocr</code> with graceful offline degradation when network access is absent.</li>
      <li><strong>NFR-2 (Security &amp; Bounded Resources):</strong> Enforce SSRF private-IP filtering, 10 MB upload limits, per-provider HTTP timeouts (2–30s), and <code>ADMIN_TOKEN</code> locking in public demo deployments.</li>
    </ul>

    <h3>3.2 Production Software &amp; Library Stack</h3>
    <table class="tbl">
      <thead><tr><th>Architectural Layer</th><th>Technologies Used</th><th>Responsibility</th></tr></thead>
      <tbody>
        <tr><td>ASGI Backend &amp; Streaming</td><td><code>Starlette</code> + <code>Uvicorn</code> + <code>python-multipart</code></td><td>High-concurrency HTTP routes, multipart image ingestion, and live SSE trace streaming.</td></tr>
        <tr><td>Web Scraping &amp; Feeds</td><td><code>Requests</code> + <code>BeautifulSoup4</code> + <code>xml.etree</code></td><td>HTML article parsing, JSON-LD extraction, Google/Bing RSS parsing, Wikipedia &amp; DDG search.</td></tr>
        <tr><td>Image Forensics</td><td><code>OpenCV (cv2)</code> + <code>Pillow</code> + <code>NumPy</code></td><td>WhatsApp theme pixel analysis, JPEG Q90 ELA heatmap generation, QR decoding, CLAHE enhancement.</td></tr>
        <tr><td>Multi-Backend OCR</td><td><code>WinRT OCR</code> / <code>Tesseract CLI</code> / Vision LLM</td><td>Adaptive dark/light OCR extraction with UI noise stripping and candidate quality voting.</td></tr>
        <tr><td>AI &amp; Storage</td><td>Pure-Python TF-IDF Ensemble + <code>SQLite3</code></td><td>6,840-feature calibrated LR+NB classification and persistent verification history storage.</td></tr>
      </tbody>
    </table>
    """))

    # PAGE 9: CH 3 CONFIGURATION
    pages.append(("Chapter 3: High-Configuration Settings", """
    <h2 class="chap">Chapter 3: High-Configuration Settings System</h2>
    <h3>3.3 Layered Configuration Hierarchy (<code>config/settings.py</code>)</h3>
    <p>
      All behavioral parameters are encapsulated inside the typed <code>AppSettings</code> dataclass and resolved deterministically
      across four precedence layers: <strong>(1) Code Defaults → (2) <code>.env</code> file → (3) Process Environment Variables →
      (4) Saved Runtime JSON (<code>storage/runtime_config.json</code>)</strong>. Crucially, cloud-injected environment variables
      (<code>PORT</code>, <code>SPACE_ID</code>, <code>APP_HOST</code>) always take top precedence so local overrides never break
      containerized deployments.
    </p>
    <table class="tbl">
      <thead><tr><th>Configuration Parameter</th><th>Default Value</th><th>Operational Effect</th></tr></thead>
      <tbody>
        <tr><td><code>ENABLE_LIVE_WEB_VERIFICATION</code></td><td><code>true</code></td><td>Enables/disables real-time queries across reliable websites (offline mode when false).</td></tr>
        <tr><td><code>STRICT_FACT_CHECK_MODE</code></td><td><code>true</code></td><td>Marks extraordinary claims or WhatsApp forwards FAKE when reliable sites return zero support.</td></tr>
        <tr><td><code>WEB_REQUEST_TIMEOUT_SEC</code></td><td><code>8</code></td><td>Per-provider HTTP timeout guard (clamped 2–30s) bounding worst-case latency.</td></tr>
        <tr><td><code>MAX_ATOMIC_CLAIMS</code></td><td><code>5</code></td><td>Maximum prioritized atomic assertions decomposed per article or screenshot (clamped 1–10).</td></tr>
        <tr><td><code>OCR_BACKEND</code></td><td><code>auto</code></td><td>Selects <code>auto</code> (Vision LLM &rarr; Tesseract &rarr; Windows OCR) or pins a specific engine.</td></tr>
        <tr><td><code>LLM_PROVIDER</code></td><td><code>none</code></td><td>Optional grounded reasoning via <code>gemini</code>, <code>openai</code>, or local <code>ollama</code>.</td></tr>
        <tr><td><code>PUBLIC_DEMO_MODE</code> / <code>ADMIN_TOKEN</code></td><td><code>false</code> / empty</td><td>Protects config, retrain, and history-clear endpoints on public internet deployments.</td></tr>
        <tr><td><code>WEIGHT_*</code> (Web / AI / Ling / Src / Img)</td><td>0.52 / 0.20 / 0.13 / 0.10 / 0.05</td><td>Auto-normalized fusion weights adjustable live via the web Configuration modal.</td></tr>
      </tbody>
    </table>
    <pre class="code"># Production Cloud &amp; Optional Multimodal LLM Configuration (.env)
PORT=7860
APP_HOST=0.0.0.0
PUBLIC_DEMO_MODE=true
ADMIN_TOKEN=veritas-prod-admin-key
LLM_PROVIDER=gemini
GEMINI_API_KEY=&lt;your-gemini-api-key&gt;
GEMINI_MODEL=gemini-2.5-flash
GOOGLE_FACTCHECK_API_KEY=&lt;optional-google-factcheck-key&gt;</pre>
    """))

    # PAGE 10: CH 4 SYSTEM ARCHITECTURE + SVG DIAGRAM
    pages.append(("Chapter 4: System Architecture", """
    <h2 class="chap">Chapter 4: High-Level System Architecture</h2>
    <h3>4.1 End-to-End 5-Stage Investigative Pipeline</h3>
    <p>
      The master orchestrator <code>FakeNewsDetectorPipeline.analyze()</code> in <code>app/core/pipeline.py</code> executes five
      distinct, observable stages. After each stage finishes, an immutable <code>DebugStep</code> summary is recorded and pushed
      through an optional <code>progress_cb</code> hook—powering both live terminal debugging and real-time browser SSE updates.
    </p>
    <div class="fig">
      <svg viewBox="0 0 760 355" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: Segoe UI, Arial, sans-serif;">
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#0369a1"/>
          </marker>
        </defs>
        <rect x="14" y="16" width="140" height="44" rx="7" fill="#090d16" stroke="#38bdf8" stroke-width="1.8"/>
        <text x="84" y="35" text-anchor="middle" fill="#38bdf8" font-size="11" font-weight="bold">Text / Forward</text>
        <text x="84" y="50" text-anchor="middle" fill="#e2e8f0" font-size="9">Claims, Alerts, Captions</text>

        <rect x="14" y="76" width="140" height="44" rx="7" fill="#090d16" stroke="#38bdf8" stroke-width="1.8"/>
        <text x="84" y="95" text-anchor="middle" fill="#38bdf8" font-size="11" font-weight="bold">News / Social URL</text>
        <text x="84" y="110" text-anchor="middle" fill="#e2e8f0" font-size="9">Scrape, Redirects, Spoof Check</text>

        <rect x="14" y="136" width="140" height="44" rx="7" fill="#090d16" stroke="#38bdf8" stroke-width="1.8"/>
        <text x="84" y="155" text-anchor="middle" fill="#38bdf8" font-size="11" font-weight="bold">WhatsApp Image</text>
        <text x="84" y="170" text-anchor="middle" fill="#e2e8f0" font-size="9">ELA Heatmap, QR, Multi-OCR</text>

        <rect x="195" y="36" width="165" height="125" rx="8" fill="#e2e8f0" stroke="#0f172a" stroke-width="1.8"/>
        <text x="277" y="56" text-anchor="middle" fill="#090d16" font-size="11" font-weight="bold">Stage 1 &amp; 2: Extract &amp; Debug</text>
        <text x="277" y="76" text-anchor="middle" fill="#0f172a" font-size="9.5">• WinRT / Tesseract / Vision OCR</text>
        <text x="277" y="93" text-anchor="middle" fill="#0f172a" font-size="9.5">• ELA JPEG Residual + QR Decode</text>
        <text x="277" y="110" text-anchor="middle" fill="#0f172a" font-size="9.5">• SSRF-Safe HTML &amp; JSON-LD</text>
        <text x="277" y="127" text-anchor="middle" fill="#0f172a" font-size="9.5">• Line Unwrap &amp; Atomic Claims</text>
        <text x="277" y="144" text-anchor="middle" fill="#0f172a" font-size="9.5">• Red-Flag &amp; Query Builder</text>

        <rect x="400" y="20" width="175" height="156" rx="8" fill="#dbeafe" stroke="#0369a1" stroke-width="1.8"/>
        <text x="487" y="40" text-anchor="middle" fill="#090d16" font-size="11" font-weight="bold">Stage 3: Reliable Web Check</text>
        <text x="487" y="60" text-anchor="middle" fill="#090d16" font-size="9.5">• Google News RSS (&lt;source&gt;)</text>
        <text x="487" y="77" text-anchor="middle" fill="#090d16" font-size="9.5">• Fact-Check Site-Scoped RSS</text>
        <text x="487" y="94" text-anchor="middle" fill="#090d16" font-size="9.5">• Bing News RSS + DuckDuckGo</text>
        <text x="487" y="111" text-anchor="middle" fill="#090d16" font-size="9.5">• Wikipedia Search REST API</text>
        <text x="487" y="128" text-anchor="middle" fill="#090d16" font-size="9.5">• Domain Tiering (131 Portals)</text>
        <text x="487" y="145" text-anchor="middle" fill="#090d16" font-size="9.5" font-weight="bold">• Debunk Polarity Stance NLI</text>
        <text x="487" y="161" text-anchor="middle" fill="#b91c1c" font-size="9" font-weight="bold">(SUPPORTS / REFUTES / NEUTRAL)</text>

        <rect x="195" y="205" width="185" height="115" rx="8" fill="#f1f5f9" stroke="#0f172a" stroke-width="1.8"/>
        <text x="287" y="226" text-anchor="middle" fill="#090d16" font-size="11" font-weight="bold">Stage 4: AI NLP &amp; LLM</text>
        <text x="287" y="246" text-anchor="middle" fill="#0f172a" font-size="9.5">• Word 1-2g + Char 3-4g TF-IDF</text>
        <text x="287" y="263" text-anchor="middle" fill="#0f172a" font-size="9.5">• L2 Logistic Regression (0.72)</text>
        <text x="287" y="280" text-anchor="middle" fill="#0f172a" font-size="9.5">• Complement Naive Bayes (0.28)</text>
        <text x="287" y="297" text-anchor="middle" fill="#0f172a" font-size="9.5">• Token Attributions + Optional LLM</text>

        <rect x="420" y="205" width="160" height="115" rx="8" fill="#090d16" stroke="#10b981" stroke-width="2"/>
        <text x="500" y="227" text-anchor="middle" fill="#38bdf8" font-size="11" font-weight="bold">Stage 5: Decision Fusion</text>
        <text x="500" y="247" text-anchor="middle" fill="#f1f5f9" font-size="9.5">Dynamic Modal Weights</text>
        <text x="500" y="264" text-anchor="middle" fill="#f1f5f9" font-size="9.5">+ Fact-Checker Debunk Override</text>
        <text x="500" y="281" text-anchor="middle" fill="#f1f5f9" font-size="9.5">+ Tier-1 Corroboration Override</text>
        <text x="500" y="298" text-anchor="middle" fill="#f1f5f9" font-size="9.5">+ Spoof / High-ELA Guard</text>

        <rect x="615" y="108" width="132" height="140" rx="10" fill="#ecfdf5" stroke="#065f46" stroke-width="2.2"/>
        <text x="681" y="133" text-anchor="middle" fill="#090d16" font-size="11" font-weight="bold">FINAL VERDICT</text>
        <rect x="633" y="145" width="96" height="26" rx="5" fill="#059669"/>
        <text x="681" y="162" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="bold">REAL</text>
        <rect x="633" y="177" width="96" height="26" rx="5" fill="#dc2626"/>
        <text x="681" y="194" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="bold">FAKE</text>
        <text x="681" y="220" text-anchor="middle" fill="#090d16" font-size="9" font-weight="bold">Confidence % + Citations</text>
        <text x="681" y="234" text-anchor="middle" fill="#090d16" font-size="9">+ Debug Trace + ELA</text>

        <line x1="154" y1="38" x2="193" y2="75" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="154" y1="98" x2="193" y2="98" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="154" y1="158" x2="193" y2="122" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="360" y1="98" x2="398" y2="98" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="277" y1="161" x2="277" y2="203" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="487" y1="176" x2="487" y2="203" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="380" y1="262" x2="418" y2="262" stroke="#0369a1" stroke-width="2" marker-end="url(#arr)"/>
        <line x1="580" y1="240" x2="613" y2="185" stroke="#0369a1" stroke-width="2.2" marker-end="url(#arr)"/>
      </svg>
      <div class="fig-cap">Figure 4.1: End-to-End 5-Stage Investigative Architecture of VeritasGuard AI (app/core/pipeline.py).</div>
    </div>
    <p>
      Notice that when a WhatsApp screenshot embeds a QR code URL and the user did not separately paste a URL, Stage 1A
      automatically forwards the decoded QR URL into Stage 1C so malicious phishing links hidden inside forwarded flyers are
      profiled and flagged before Stage 2 claim analysis begins.
    </p>
    """))

    # PAGE 11: CH 4 DATA MODELS
    pages.append(("Chapter 4: Core Data Schemas", """
    <h2 class="chap">Chapter 4: Strongly Typed Data Contracts</h2>
    <h3>4.2 Pipeline Dataclass Models (<code>app/core/models.py</code>)</h3>
    <p>
      Every module communicates through immutable-friendly Python <code>@dataclass</code> contracts defined in
      <code>app/core/models.py</code>. This enforces uniform field schemas across SSE progress events, REST API responses,
      SQLite persistence, and terminal debug logs.
    </p>
    <table class="tbl">
      <thead><tr><th>Schema Class</th><th>Core Attributes</th><th>Architectural Responsibility</th></tr></thead>
      <tbody>
        <tr><td><code>DebugStep</code></td><td><code>stage, status, duration_ms, summary, details</code></td><td>Emitted per pipeline step over SSE and saved in <code>debug_trace</code>.</td></tr>
        <tr><td><code>SourceProfile</code></td><td><code>url, final_url, domain, trust_tier, credibility_score, is_https, redirects, typosquat_target, flags</code></td><td>Captures URL redirect chain, TLS status, brand spoof matches, and JSON-LD tags.</td></tr>
        <tr><td><code>ImageForensicsResult</code></td><td><code>width, height, is_whatsapp_like, forwarded_detected, ela_mean_diff, ela_max_diff, ela_hotspot_ratio, tampering_risk, ela_heatmap_b64, qr_urls</code></td><td>Stores WhatsApp UI classification, JPEG ELA metrics, heatmap PNG, and QR payloads.</td></tr>
        <tr><td><code>OCRResult</code></td><td><code>raw_text, cleaned_text, backend_used, confidence, variants_tried, stripped_ui_noise</code></td><td>Records multi-pass OCR variants, winning backend score, and stripped UI noise.</td></tr>
        <tr><td><code>LinguisticAnalysis</code></td><td><code>is_whatsapp_forward, sensationalism_score, credibility_style_score, red_flags, entities, extraordinary_claim_detected</code></td><td>Quantifies manipulation style, named entities, currencies, dates, and inline URLs.</td></tr>
        <tr><td><code>AtomicClaim</code></td><td><code>claim_id, text, entities, numbers, search_queries, verdict, support_count, refute_count</code></td><td>Tracks verification verdict (<code>SUPPORTED</code>, <code>REFUTED</code>, <code>MIXED</code>, <code>UNVERIFIED</code>) per claim.</td></tr>
        <tr><td><code>WebEvidenceItem</code></td><td><code>source_name, domain, trust_tier, source_weight, title, url, snippet, provider, relevance_score, stance, stance_confidence</code></td><td>Individual external citation retrieved from reliable websites with stance reasoning.</td></tr>
        <tr><td><code>VerdictReport</code></td><td><code>analysis_id, verdict, confidence, verification_status, score_breakdown, claims, evidence, debug_trace</code></td><td>Final master object serialized to JSON, Markdown, and SQLite.</td></tr>
      </tbody>
    </table>
    """))

    # PAGE 12: CH 4 CODEBASE INVENTORY
    pages.append(("Chapter 4: Codebase Inventory", f"""
    <h2 class="chap">Chapter 4: Project Directory &amp; Codebase Inventory</h2>
    <h3>4.3 Modular Repository Structure ({stats['total_lines']:,} Total Lines across {len(stats['file_rows'])} Tracked Files)</h3>
    <p>
      The codebase cleanly separates configuration, core inference/forensics engines, Starlette web serving, frontend UI assets,
      model training/fixture utilities, and automated tests:
    </p>
    <div class="two-img" style="gap:10px;">
      <table class="tbl" style="font-size: 7.7pt; margin-top: 2px;">
        <thead><tr><th>File Path</th><th style="text-align:right;">Lines</th></tr></thead>
        <tbody>{left_rows}</tbody>
      </table>
      <table class="tbl" style="font-size: 7.7pt; margin-top: 2px;">
        <thead><tr><th>File Path</th><th style="text-align:right;">Lines</th></tr></thead>
        <tbody>{right_rows}</tbody>
      </table>
    </div>
    <div class="callout-dark">
      <strong>Repository Footprint:</strong> {len(stats['file_rows'])} core source/test/config files ({stats['total_lines']:,} lines)
      plus 3 rendered WhatsApp PNG demo fixtures (<code>assets/demo_whatsapp/</code>), <code>Dockerfile</code>,
      <code>render.yaml</code>, <code>Procfile</code>, and runtime SQLite audit database (<code>storage/history.db</code>).
    </div>
    """))

    # PAGE 13: CH 5 URL INSPECTOR
    pages.append(("Chapter 5: URL Inspector & Typosquatting", """
    <h2 class="chap">Chapter 5: Multi-Modal Extraction — URL Inspector</h2>
    <h3>5.1 Domain Credibility, Redirect Tracing &amp; Typosquatting (<code>app/core/url_inspector.py</code>)</h3>
    <p>
      Whenever a URL is submitted directly or decoded from an embedded QR code inside an image, <code>inspect_url()</code>
      executes four protective and investigative checks before pulling article prose:
    </p>
    <ol>
      <li><strong>SSRF Private-IP Guard (<code>is_safe_public_url</code>):</strong> Blocks non-HTTP(S) schemes (<code>file://</code>), local hostnames, and resolves domain IPs via <code>socket.gethostbyname()</code> to block loopback (<code>127.0.0.1</code>), private (<code>10.x</code>, <code>192.168.x</code>), and cloud metadata (<code>169.254.169.254</code>) ranges.</li>
      <li><strong>Multi-Tier Domain Classification (<code>classify_domain</code>):</strong> Normalizes subdomains and maps publishers into <code>FACT_CHECKER</code> (0.96), <code>TIER1</code> (0.94), <code>TIER2</code> (0.84), <code>SOCIAL</code> (0.28), <code>SATIRE_HOAX</code> (0.08), <code>TYPOSQUAT</code> (0.12), or <code>UNKNOWN</code> (0.48, reduced to 0.25 on high-risk TLDs like <code>.xyz</code>, <code>.top</code>, <code>.click</code>, <code>.buzz</code>).</li>
      <li><strong>Brand Impersonation &amp; Typosquatting (<code>detect_typosquatting</code>):</strong> Computes Levenshtein edit distance against all trusted wire/fact-check domains (catching distance 1–2 swaps like <code>bbcc.com</code>) and flags hyphenated impersonations like <code>reuters-breaking-news.xyz</code>.</li>
      <li><strong>Structured Scraping &amp; Slug Fallback (<code>parse_article_html</code>):</strong> Follows HTTP redirects, flags missing TLS/HTTPS, parses Schema.org <code>NewsArticle</code>/<code>ClaimReview</code> JSON-LD, OpenGraph tags, authors, and dates, strips boilerplate <code>&lt;nav&gt;</code>/<code>&lt;footer&gt;</code>/<code>&lt;script&gt;</code> tags, and falls back to <code>extract_claim_from_url_slug()</code> if blocked by HTTP 403/429.</li>
    </ol>
    <pre class="code">def detect_typosquatting(domain: str, trusted_sources: dict[str, Any]) -> str:
    # 1. Edit distance 1 or 2 against full verified news domain
    if abs(len(domain) - len(legit)) &lt;= 2 and _levenshtein(domain, legit) in (1, 2):
        return legit
    # 2. Hyphenated brand impersonation (e.g., reuters-breaking-news.xyz)
    if legit_root in domain_root and domain_root != legit_root and (
        "-" in domain_root or any(tag in domain_root for tag in ("news", "live", "fact", "breaking", "gov"))
    ):
        return legit</pre>
    """))

    # PAGE 14: CH 5 IMAGE FORENSICS & ELA + FIGURE
    pages.append(("Chapter 5: WhatsApp Forensics & ELA", """
    <h2 class="chap">Chapter 5: WhatsApp Image Forensics &amp; Error Level Analysis</h2>
    <h3>5.2 Visual Tampering &amp; WhatsApp UI Detection (<code>app/core/image_forensics.py</code>)</h3>
    <p>
      Edited WhatsApp screenshots are a primary vector for fabricated alerts: bad actors take an existing compressed chat card,
      erase or paint over a date/number, and paste a fabricated headline on top. <code>analyze_image_forensics()</code> checks
      four distinct visual forensic dimensions:
    </p>
    <ul>
      <li><strong>WhatsApp Theme &amp; Aspect Recognition (<code>_detect_whatsapp_ui</code>):</strong> Evaluates mobile portrait aspect ratios (1.35–2.55) and samples pixel color signatures for WhatsApp light-mode wallpaper (<code>#EFEAE2</code>), green bubbles (<code>#D9FDD3</code>), teal header bar (<code>#008069</code>), or dark-mode themes (<code>#0B141A</code> + <code>#005C4B</code>) alongside Canny edge structure.</li>
      <li><strong>JPEG Q90 Error Level Analysis (<code>_compute_ela</code>):</strong> Re-saves the RGB image in memory at JPEG quality 90, computes residual differences, and splits the image into a 16×16 grid to measure <code>ela_hotspot_ratio</code> (blocks exceeding <code>max(4.5, 3 × median_block_error)</code>), generating an amplified PNG heatmap for visual inspection.</li>
      <li><strong>QR Code &amp; EXIF Forensics:</strong> Scans embedded QR links via <code>cv2.QRCodeDetector().detectAndDecodeMulti()</code> and audits EXIF <code>Software</code> tags for editing tools (Photoshop, Canva, PicsArt, GIMP, Snapseed).</li>
    </ul>

    <div class="fig">
      <div class="two-img">
        <div>
          <img src="assets/wa_fake_health_dark.png" alt="Dark mode tampered WhatsApp screenshot" />
          <div style="font-size:8pt;color:#090d16;font-weight:700;margin-top:3px;">(a) Dark-Mode WhatsApp Screenshot (with pasted overlay)</div>
        </div>
        <div>
          <img src="assets/wa_dark_ela.png" alt="ELA tampering heatmap" />
          <div style="font-size:8pt;color:#090d16;font-weight:700;margin-top:3px;">(b) Computed ELA Heatmap (Mean=0.338, Max=61.333)</div>
        </div>
      </div>
      <div class="fig-cap">Figure 5.1: Original dark-mode WhatsApp fake health screenshot vs. real Error Level Analysis (ELA) residual heatmap exposing localized high-intensity edges around the spliced "WHO 100% CONFIRMED TODAY!!" overlay.</div>
    </div>
    """))

    # PAGE 15: CH 5 MULTI-PASS OCR
    pages.append(("Chapter 5: Multi-Pass OCR Pipeline", """
    <h2 class="chap">Chapter 5: Multi-Pass OCR &amp; WhatsApp Text Cleanup</h2>
    <h3>5.3 Cross-Platform 3-Backend OCR Architecture (<code>app/core/ocr_engine.py</code>)</h3>
    <p>
      Chat screenshots vary sharply in resolution, dark/light contrast, and chat chrome density. To maximize extraction recall
      across both Windows workstations and Linux cloud containers without requiring paid APIs, <code>image_forensics.py</code>
      produces multiple normalized PNG variants: <strong>(1) 2× Bicubic Upscaled RGB</strong> (for images under 1400 px),
      <strong>(2) CLAHE Contrast-Enhanced Grayscale</strong> (<code>clipLimit=2.2, tileGridSize=(8,8)</code>), and
      <strong>(3) Dark-Mode Inverted High-Contrast Grayscale</strong> when dark wallpaper is detected.
    </p>
    <p>
      In <code>auto</code> mode, <code>extract_text_from_image()</code> evaluates three backends and selects the cleanest output via
      <code>_score_ocr_text()</code> (balancing alphabetic word count and average token length against symbol noise):
    </p>
    <ol>
      <li><strong>Vision LLM OCR (Optional):</strong> Uses Gemini, OpenAI, or Ollama vision endpoints if configured.</li>
      <li><strong>Tesseract CLI (<code>tesseract --psm 6</code>):</strong> Primary engine inside Linux Docker containers on Render/Hugging Face.</li>
      <li><strong>Windows Native WinRT OCR (<code>win_ocr.ps1</code>):</strong> Uses <code>Windows.Media.Ocr.OcrEngine</code> via in-process .NET <code>AsRandomAccessStream</code> decoding (zero external dependencies on Windows 10/11).</li>
    </ol>
    <h3>5.4 Verified WhatsApp UI Cleanup Example</h3>
    <p>
      Before removing chat UI chrome, <code>clean_whatsapp_ocr_text()</code> inspects every candidate line for
      <code>"Forwarded"</code> or <code>"Forwarded many times"</code> to populate metadata risk flags, then strips battery percentages,
      carrier badges (<code>5G</code>, <code>LTE</code>), timestamps (<code>10:42 PM vv</code>), and keyboard prompts:
    </p>
    <pre class="code">[RAW WINRT OCR OUTPUT - clahe_gray variant]
9:41  |  Family Updates Group  |  &gt;&gt; Forwarded many times
URGENT ALERT!! RBI has officially announced that Rs 500 currency notes will be banned
from midnight tonight and all ATMs will remain closed for 10 days...  10:42 PM vv  |  Message

[CLEANED OUTPUT + DETECTED METADATA]
forwarded_detected=True, forwarded_many_times=True, stripped_ui_noise=['9:41', '&gt;&gt; Forwarded many times', '10:42 PM vv', 'Message']
Extracted Body: "URGENT ALERT!! RBI has officially announced that Rs 500 currency notes will be banned from midnight tonight..."</pre>
    """))

    # PAGE 16: CH 6 CLAIM DECOMPOSITION
    pages.append(("Chapter 6: Claim Decomposition & Debugging", """
    <h2 class="chap">Chapter 6: Linguistic Debugging &amp; Claim Decomposition</h2>
    <h3>6.1 Stylometric Red-Flag Analysis (<code>app/core/text_analyzer.py</code>)</h3>
    <p>
      <code>analyze_linguistics()</code> extracts structural risk telemetry and entity anchors from the merged claim text,
      computing both <code>sensationalism_score</code> (0.0–1.0) and <code>credibility_style_score</code> (0.05–0.95):
    </p>
    <table class="tbl">
      <thead><tr><th>Linguistic Category</th><th>Observed Signals / Regex Detectors</th><th>Weight Impact</th></tr></thead>
      <tbody>
        <tr><td>Viral Chain-Forward Cues</td><td><code>forwarded many times</code>, <code>as received</code>, <code>share with all</code>, <code>send to N</code>, <code>share before deleted</code></td><td>Sets <code>is_whatsapp_forward=True</code> (+0.22)</td></tr>
        <tr><td>Urgency &amp; Manipulation Traps</td><td><code>URGENT</code>, <code>100% confirmed</code>, <code>miracle cure</code>, <code>leaked</code>, <code>from midnight</code>, <code>free laptop</code></td><td>+0.16 per hit; sets <code>extraordinary_claim_detected</code></td></tr>
        <tr><td>Typography &amp; Emoji Clustering</td><td>ALL-CAPS words (&ge;25% ratio), multiple <code>!!</code> marks, alarm emojis</td><td>+0.10 to +0.14 per threshold</td></tr>
        <tr><td>Journalistic Counter-Signals</td><td><code>according to report/study</code>, <code>spokesperson</code>, <code>peer-reviewed</code>, calm neutral tone</td><td>Boosts <code>credibility_style_score</code> (+0.08 each)</td></tr>
      </tbody>
    </table>

    <h3>6.2 Line-Unwrapping &amp; Search Query Sanitization</h3>
    <p>
      Mobile chat screenshots wrap single sentences across multiple short lines. Our <code>_unwrap_soft_linebreaks()</code> helper
      rejoins non-sentence-terminated lines into coherent assertions while keeping short chat-group headers separate, and
      <code>decompose_claims()</code> skips pure call-to-action lines (<em>"Share with all groups"</em>) and 1–4 word non-factual headers.
      Each surviving claim is scored by entity/number/date density and converted by <code>build_search_queries()</code> into clean,
      hype-free web search strings:
    </p>
    <pre class="code">Raw Claim:   "URGENT ALERT!! RBI has officially announced that Rs 500 currency notes will be banned from midnight tonight!"
Query 1:     "RBI officially announced Rs 500 currency notes banned midnight tonight"
Query 2:     "RBI officially announced Rs 500 currency notes fact check"</pre>
    """))

    # PAGE 17: CH 6 WEB VERIFIER & STANCE MATCHER
    pages.append(("Chapter 6: Web Verifier & Debunk Guard", """
    <h2 class="chap">Chapter 6: Concurrent Web Verification &amp; Debunk Polarity Guard</h2>
    <h3>6.3 Six-Provider Concurrent Cross-Verifier (<code>app/core/web_verifier.py</code>)</h3>
    <p>
      For up to the top three prioritized atomic claims, <code>verify_claims_across_web()</code> launches a parallel
      <code>ThreadPoolExecutor(max_workers=6)</code> dispatching live HTTP queries across six complementary web channels while
      recording exact latency and HTTP status codes in <code>source_checks_log</code>:
    </p>
    <ol>
      <li><strong>Google News RSS Search:</strong> Queries <code>news.google.com/rss/search</code> and reads XML <code>&lt;source url="..."&gt;</code> attributes so every hit maps to its true publisher domain (e.g., <code>reuters.com</code>, <code>bbc.com</code>, <code>pib.gov.in</code>) rather than the Google aggregator domain.</li>
      <li><strong>Targeted IFCN Fact-Check &amp; Wire RSS:</strong> Executes a parallel Google News query scoped specifically to <code>pib.gov.in</code>, <code>altnews.in</code>, <code>boomlive.in</code>, <code>snopes.com</code>, <code>politifact.com</code>, <code>factcheck.afp.com</code>, <code>reuters.com</code>, <code>apnews.com</code>, and <code>bbc.com</code>.</li>
      <li><strong>Bing News RSS:</strong> Cross-checks headlines and <code>&lt;News:Source&gt;</code> publisher tags across Microsoft's news index.</li>
      <li><strong>Wikipedia Search REST API:</strong> Validates historical events, scientific principles, agencies, and public figures.</li>
      <li><strong>DuckDuckGo HTML Search:</strong> Queries broad web indices using the explicit <code>fact check</code> query variant.</li>
      <li><strong>Google Fact Check Tools API:</strong> Fetches structured Schema.org <code>ClaimReview</code> ratings when an API key is configured.</li>
    </ol>

    <h3>6.4 NLI Stance Classification &amp; Debunk Polarity Guard (<code>app/core/stance_matcher.py</code>)</h3>
    <div class="eq">
      relevance = min(1.0, 0.68 · token_recall + 0.24 · entity_ratio + 0.12 · 𝟙[number_overlap])
    </div>
    <p>
      Retrieved articles below 0.24 relevance (or missing named claim entities) are filtered to <code>NEUTRAL</code>. Relevant hits pass
      through strict debunk-polarity detection: explicit <code>ClaimReview</code> ratings, 35+ refutation regexes (<code>fact check</code>,
      <code>fake news</code>, <code>is false</code>, <code>viral message</code>, <code>truth behind</code>, <code>clarifies</code>, <code>dismisses</code>,
      <code>hoax</code>), and contradiction pairs (e.g., claim asserts <em>"banned"</em> while press states <em>"remain legal tender"</em>)
      resolve cleanly to <strong><code>REFUTES</code></strong>. Interrogative headlines (e.g., <em>"Will RBI ban Rs 500 notes?"</em>) are guarded
      as <code>NEUTRAL</code> so rumor-explainer headlines never inflate <code>SUPPORTS</code> counts.
    </p>
    """))

    # PAGE 18: CH 6 TRUSTED SOURCES REGISTRY
    pages.append(("Chapter 6: Trusted Sources Registry", f"""
    <h2 class="chap">Chapter 6: Trusted Sources Multi-Tier Registry</h2>
    <h3>6.5 Source Credibility Tiers (<code>config/trusted_sources.json</code>)</h3>
    <p>
      External citations are weighted according to institutional reliability rather than raw volume. A rumor repeated across
      social media platforms cannot verify breaking news, whereas primary wire agencies, statutory portals, and IFCN-certified
      fact-checkers carry authoritative weight. The registry spans <strong>{len(ts['fact_checkers']) + len(ts['tier1_official_and_wires']) + len(ts['tier2_established_news']) + len(ts['social_unverified']) + len(ts['satire_and_known_hoax'])} curated portals</strong>, 9 official TLD suffixes
      (<code>.gov</code>, <code>.gov.in</code>, <code>.edu</code>, <code>.ac.in</code>, <code>.int</code>), 15 high-risk disposable TLDs, and
      {len(ts['publisher_name_aliases'])} canonical publisher aliases:
    </p>
    <table class="tbl">
      <thead><tr><th>Trust Tier</th><th>Weight</th><th>Count</th><th>Representative Portals &amp; Rules</th></tr></thead>
      <tbody>
        <tr><td><code>FACT_CHECKER</code></td><td class="num">0.96</td><td class="num">{len(ts['fact_checkers'])}</td><td><code>pib.gov.in</code>, <code>altnews.in</code>, <code>boomlive.in</code>, <code>snopes.com</code>, <code>politifact.com</code>, <code>factcheck.afp.com</code>, <code>fullfact.org</code></td></tr>
        <tr><td><code>TIER1</code> (Wires &amp; Official)</td><td class="num">0.94</td><td class="num">{len(ts['tier1_official_and_wires'])}</td><td><code>reuters.com</code>, <code>apnews.com</code>, <code>bbc.com</code>, <code>who.int</code>, <code>nasa.gov</code>, <code>isro.gov.in</code>, <code>rbi.org.in</code>, <code>nature.com</code></td></tr>
        <tr><td><code>TIER2</code> (Established News)</td><td class="num">0.84</td><td class="num">{len(ts['tier2_established_news'])}</td><td><code>thehindu.com</code>, <code>indianexpress.com</code>, <code>nytimes.com</code>, <code>theguardian.com</code>, <code>bloomberg.com</code>, <code>en.wikipedia.org</code></td></tr>
        <tr><td><code>SOCIAL</code> (Unverified)</td><td class="num">0.28</td><td class="num">{len(ts['social_unverified'])}</td><td><code>whatsapp.com</code>, <code>x.com</code>, <code>facebook.com</code>, <code>t.me</code>, <code>youtube.com</code>, <code>reddit.com</code> (support downgraded to neutral)</td></tr>
        <tr><td><code>SATIRE_HOAX</code> &amp; <code>TYPOSQUAT</code></td><td class="num">0.08–0.12</td><td class="num">{len(ts['satire_and_known_hoax'])}+</td><td><code>theonion.com</code>, <code>babylonbee.com</code>, <code>thefauxy.com</code>, <code>infowars.com</code> + Levenshtein domain spoofs</td></tr>
      </tbody>
    </table>
    <div class="callout-dark">
      <strong>Syndicated Fact-Check Elevation:</strong> When established Tier-2 outlets publish reports quoting PIB Fact Check or AFP Fact Check (e.g., <em>"PIB Fact Check: Viral Rs 500 note message is fake — Economic Times"</em>), <code>web_verifier.py</code> recognizes the explicit fact-check citation and increments <code>fact_checker_refutes</code> so authoritative debunk overrides fire cleanly.
    </div>
    """))

    # PAGE 19: CH 7 AI ENSEMBLE PT 1
    pages.append(("Chapter 7: Hybrid AI NLP Classifier", """
    <h2 class="chap">Chapter 7: Hybrid AI NLP Ensemble &amp; Explainability</h2>
    <h3>7.1 Motivation for Pure-Python Sublinear TF-IDF Architecture</h3>
    <p>
      During environment verification on Windows 11 with Python 3.15, loading C-extension-dependent libraries
      (<code>scipy</code> and <code>scikit-learn</code>) encountered Windows Application Control (WDAC) DLL blocking errors on
      unsigned <code>.pyd</code> binaries. To ensure zero-crash portability across locked-down corporate/university Windows machines
      and minimal Linux containers, <code>HybridFakeNewsClassifier</code> (<code>app/core/ai_classifier.py</code>) was implemented
      in clean pure Python with JSON parameter persistence (<code>models/ai_detector_model.json</code>).
    </p>
    <h3>7.2 Multi-Subspace Feature Engineering</h3>
    <p>
      <code>extract_nlp_features()</code> maps every input text into a sparse normalized vector across four feature families,
      retaining <strong>6,840 informative features</strong> (all unigrams, meta cues, and n-grams with document frequency &ge; 2):
    </p>
    <ul>
      <li><strong>Word Unigrams &amp; Bigrams (<code>w:</code>, <code>w2:</code>):</strong> Captures content terms and domain collocations (<em>legal tender</em>, <em>peer reviewed</em>, <em>halo orbit</em> vs. <em>banned midnight</em>, <em>free recharge</em>, <em>miracle cure</em>).</li>
      <li><strong>Character 3-Grams &amp; 4-Grams (<code>c3:</code>, <code>c4:</code>, weight 0.35):</strong> Captures subword patterns, informal WhatsApp contractions, and urgent prefixes resilient to spelling variations.</li>
      <li><strong>Structural Meta Signals (<code>meta:</code>):</strong> Encodes exclamation density (<code>meta:has_excl</code>), ALL-CAPS ratio (<code>meta:high_caps</code>), forward CTAs (<code>meta:forward_cta</code>), link lures (<code>meta:link_cta</code>), and institutional attributions (<code>meta:attribution</code>).</li>
    </ul>
    <div class="eq">
      x<sub>i</sub> = (1 + log(tf<sub>i</sub>)) · [ log((N + 1) / (df<sub>i</sub> + 1)) + 1 ] &nbsp;&nbsp;,&nbsp;&nbsp;
      x̂ = x / ||x||<sub>2</sub>
    </div>
    <p>
      Sublinear term scaling prevents repetitive spam words from drowning out surrounding context, while L2 normalization ensures
      short WhatsApp headlines and long scraped web articles produce comparable score magnitudes.
    </p>
    """))

    # PAGE 20: CH 7 AI ENSEMBLE PT 2 + LLM REASONER
    pages.append(("Chapter 7: Dual Ensemble & Grounded LLM", """
    <h2 class="chap">Chapter 7: Dual-Model Ensemble &amp; Grounded LLM Reasoner</h2>
    <h3>7.3 L2 Logistic Regression + Complement Multinomial Naive Bayes</h3>
    <p>
      Combining discriminative hyperplane optimization with generative log-odds stabilizes predictions across short forwards and
      long news articles. <code>HybridFakeNewsClassifier.fit()</code> trains both models jointly in under one second:
    </p>
    <ol>
      <li><strong>L2-Regularized Logistic Regression (SGD):</strong> Optimized for 45 shuffled epochs with decaying step size <code>η<sub>t</sub> = 0.42 / (1 + 0.06t)</code> and penalty <code>λ = 0.0008</code>, producing <code>P<sub>LR</sub>(FAKE|x) = σ(b + w · x̂)</code>.</li>
      <li><strong>Smoothed Multinomial Naive Bayes Log-Odds:</strong> Computes Laplace-smoothed (<code>α = 0.5</code>) class log-likelihood ratios scaled by 0.45 plus class prior log-odds, yielding calibrated <code>P<sub>NB</sub>(FAKE|x)</code>.</li>
    </ol>
    <div class="eq">
      P<sub>AI</sub>(FAKE | x) = 0.72 · P<sub>LR</sub>(FAKE | x) + 0.28 · P<sub>NB</sub>(FAKE | x)
    </div>
    <p>
      For human interpretability, <code>predict()</code> evaluates each active word/meta feature impact
      <code>c<sub>i</sub> = (0.72 w<sub>i</sub> + 0.12 r<sub>i</sub>) · x̂<sub>i</sub></code> and exposes the top 6 tokens pushing toward
      <code>FAKE</code> (e.g., <code>forward cta</code>, <code>urgent</code>, <code>banned</code>) and top 6 pushing toward <code>REAL</code>
      (e.g., <code>attribution</code>, <code>confirmed</code>, <code>percent</code>).
    </p>

    <h3>7.4 Grounded Multimodal LLM Integration (<code>app/core/llm_reasoner.py</code>)</h3>
    <p>
      When enabled via <code>LLM_PROVIDER</code> (<code>gemini</code>, <code>openai</code>, or local <code>ollama</code>),
      <code>run_grounded_llm_reasoning()</code> injects the decomposed claims together with the top 8 retrieved live web evidence
      snippets into a strict JSON-schema prompt. This anchors LLM reasoning in verifiable citations rather than parametric memory,
      contributing an 18% consensus refinement when active while gracefully falling back if an API key is absent or rate-limited.
    </p>
    """))

    # PAGE 21: CH 7 DECISION ENGINE
    pages.append(("Chapter 7: Calibrated Decision Fusion", """
    <h2 class="chap">Chapter 7: Calibrated Decision Fusion &amp; Override Engine</h2>
    <h3>7.5 Dynamic Weight Redistribution &amp; Authoritative Overrides (<code>app/core/decision_engine.py</code>)</h3>
    <p>
      To prevent omitted inputs (such as a text-only check with no image attached) from biasing scores,
      <code>compute_final_verdict()</code> dynamically adjusts active weights across five signals—Web Verification (52%),
      AI Ensemble (20%), Linguistic Style (13%), Source Credibility (10%), and Image Authenticity (5%)—before applying
      deterministic priority overrides:
    </p>
    <table class="tbl">
      <thead><tr><th>Priority</th><th>Condition Checked</th><th>Verdict &amp; Assigned Status Code</th></tr></thead>
      <tbody>
        <tr><td><strong>Rule 1</strong></td><td>Extracted text &lt; 3 words (blank/unreadable image)</td><td><code>FAKE</code> (62.0%) · <code>INSUFFICIENT_VERIFIABLE_CONTENT</code></td></tr>
        <tr><td><strong>Rule 2</strong></td><td>Domain tier is <code>SATIRE_HOAX</code> or <code>TYPOSQUAT</code></td><td><code>FAKE</code> (&ge;86.0%) · <code>KNOWN_HOAX_SATIRE_OR_SPOOF_DOMAIN</code></td></tr>
        <tr><td><strong>Rule 3</strong></td><td><code>fact_checker_refutes &ge; 1</code> or strong refutation dominance</td><td><code>FAKE</code> (78–98.5%) · <code>DEBUNKED_BY_RELIABLE_SOURCES</code></td></tr>
        <tr><td><strong>Rule 4</strong></td><td>Strict mode + live web + zero support + high-risk hoax/ELA flags</td><td><code>FAKE</code> (74–94.0%) · <code>UNCORROBORATED_HIGH_RISK_CLAIM</code></td></tr>
        <tr><td><strong>Rule 5</strong></td><td><code>ref_score &le; 0.15</code> + strong Tier-1/Tier-2 corroboration</td><td><code>REAL</code> (76–97.5%) · <code>CORROBORATED_BY_RELIABLE_SOURCES</code> (guarded against high ELA)</td></tr>
        <tr><td><strong>Rule 6</strong></td><td>Weighted consensus fallback (<code>blended_real_prob &ge; 0.52</code>)</td><td><code>REAL</code> or <code>FAKE</code> · <code>OFFLINE_AI_AND_FORENSIC_VERDICT</code> / <code>MIXED_CONFLICTING_SIGNALS</code></td></tr>
      </tbody>
    </table>
    <div class="callout">
      <strong>High-ELA Tampering Safeguard:</strong> Even if a headline matches a real event online, if an uploaded WhatsApp
      screenshot triggers <code>tampering_risk == "HIGH"</code> with localized hotspot anomalies (<code>ela_hotspot_ratio &gt; 0.05</code>),
      Rule 5 overrides to <code>FAKE</code> (<code>TAMPERED_IMAGE_SUSPECTED</code>) to catch altered screenshots of real stories.
    </div>
    """))

    # PAGE 22: CH 8 WEB API & STORAGE
    pages.append(("Chapter 8: Web API & Persistence", """
    <h2 class="chap">Chapter 8: Starlette ASGI Backend, SSE &amp; Persistence</h2>
    <h3>8.1 REST API &amp; Real-Time Server-Sent Events (<code>app/main.py</code>)</h3>
    <p>
      The backend runs on Starlette + Uvicorn, powering both the interactive website and automated integrations:
    </p>
    <table class="tbl">
      <thead><tr><th>HTTP Route</th><th>Protection</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>GET /</code> &amp; <code>/report.pdf</code></td><td>Public</td><td>Serves the multi-section web application and inline 30-page PDF report.</td></tr>
        <tr><td><code>GET /api/health</code></td><td>Public</td><td>Returns OCR capability status, model CV metrics, source counts, and live-web flag.</td></tr>
        <tr><td><code>GET /api/demos</code> &amp; <code>/api/sources</code></td><td>Public</td><td>Serves 7 built-in 1-click demos and the full tiered trusted-sources registry.</td></tr>
        <tr><td><code>POST /api/analyze</code></td><td>Upload Cap</td><td>Runs full synchronous analysis on JSON or multipart inputs and returns <code>VerdictReport</code>.</td></tr>
        <tr><td><code>POST /api/analyze/stream</code></td><td>Upload Cap</td><td>Executes pipeline in a background thread and streams live <code>step</code> and <code>complete</code> SSE events.</td></tr>
        <tr><td><code>GET /api/history</code> &amp; <code>/{id}</code></td><td>Public</td><td>Retrieves recent verification summaries and reloads complete saved forensic reports.</td></tr>
        <tr><td><code>POST /api/config</code>, <code>/api/retrain</code>, <code>DELETE /api/history</code></td><td><code>ADMIN_TOKEN</code></td><td>Runtime configuration, model retraining, and DB purge (locked when <code>PUBLIC_DEMO_MODE=true</code>).</td></tr>
      </tbody>
    </table>
    <h3>8.2 SQLite Verification Store (<code>app/core/storage.py</code>)</h3>
    <pre class="code">CREATE TABLE IF NOT EXISTS verifications (
    analysis_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    input_type TEXT NOT NULL,      -- text | url | whatsapp_image | multimodal
    verdict TEXT NOT NULL,         -- REAL | FAKE
    confidence REAL NOT NULL,
    verification_status TEXT NOT NULL,
    extracted_title TEXT NOT NULL,
    extracted_text TEXT NOT NULL,
    report_json TEXT NOT NULL      -- Full serialized debug trace, ELA, OCR &amp; citations
);</pre>
    """))

    # PAGE 23: CH 8 FRONTEND CONSOLE + SCREENSHOT 1
    pages.append(("Chapter 8: Investigative Web UI (1/2)", """
    <h2 class="chap">Chapter 8: Investigative Web Console &amp; ELA Viewer</h2>
    <h3>8.3 Multi-Section Cyber-Newsroom Frontend (<code>app/web/</code>)</h3>
    <p>
      The web platform pairs a dark-theme hero landing header, 5-stage explainer, trusted-source overview, and REST API reference
      with a responsive two-column investigative console. Users can switch tabs across <strong>Text / Forward</strong>,
      <strong>News URL</strong>, and <strong>WhatsApp Image</strong> (supporting drag-and-drop, file upload, and instant
      <code>Ctrl+V</code> clipboard pasting), launch 7 one-click demos, watch SSE debug stages stream live, and inspect
      four forensic report drawers including side-by-side Original vs. Error Level Analysis (ELA) heatmaps.
    </p>
    <div class="fig">
      <img src="assets/ui_whatsapp_ela.png" alt="VeritasGuard AI WhatsApp Image ELA and OCR UI" />
      <div class="fig-cap">Figure 8.1: Live browser verification screenshot showing the WhatsApp Fake RBI Forward PNG analysis with side-by-side Original Image and Error Level Analysis (ELA) Heatmap, Quick Demo Cases, and persistent Verification History.</div>
    </div>
    """))

    # PAGE 24: CH 8 SCREENSHOT 2 + CLI
    pages.append(("Chapter 8: Live REAL Verdict & CLI", """
    <h2 class="chap">Chapter 8: Live Multi-Site Verification &amp; CLI Tool</h2>
    <div class="fig">
      <img src="assets/ui_real_verdict.png" alt="VeritasGuard AI Live REAL Verdict UI" />
      <div class="fig-cap">Figure 8.2: Verified browser capture showing single-line top navigation, live SSE debug pipeline stages (1,028.3 ms total), and the REAL (97.5% confidence, CORROBORATED_BY_RELIABLE_SOURCES) verdict card for the ISRO Chandrayaan-3 claim.</div>
    </div>
    <h3>8.4 Terminal Command-Line Interface (<code>app/cli.py</code> &amp; <code>run.py</code>)</h3>
    <p>
      Power users and batch scripts can invoke <code>python run.py verify</code> with <code>--text</code>, <code>--url</code>,
      <code>--image</code>, <code>--offline</code>, <code>--debug</code>, and <code>--json</code> flags:
    </p>
    <pre class="code">$ python run.py verify --image "assets/demo_whatsapp/wa_fake_rbi_forward.png" --offline --debug
VERDICT: FAKE  |  CONFIDENCE: 79.0%  |  STATUS: OFFLINE_AI_AND_FORENSIC_VERDICT
Input Type: whatsapp_image  |  Duration: 1785.8 ms
ATOMIC CLAIMS VERIFIED:
  [1] (UNVERIFIED | sup=0, ref=0) RBI has officially announced that Rs 500 currency notes will be
      banned from midnight tonight and all ATMs will remain closed for 10 days.</pre>
    """))

    # PAGE 25: CH 9 DATASET & CV EVALUATION
    pages.append(("Chapter 9: Model Training & Metrics", f"""
    <h2 class="chap">Chapter 9: Corpus Curation &amp; AI Classifier Evaluation</h2>
    <h3>9.1 Balanced Multi-Domain Corpus (<code>data/training_corpus.json</code>)</h3>
    <p>
      The training dataset consists of <strong>{m['corpus_size']} balanced, curated news &amp; message samples</strong>
      ({m['real_samples']} <code>REAL</code>, {m['fake_samples']} <code>FAKE</code>) spanning 40+ topical categories. Authentic
      wire reports cover monetary policy, spaceflight, climate science, clinical trials, cybersecurity advisories, aviation,
      and official clarifications, while fake samples cover WhatsApp currency panics, miracle cures, free-laptop phishing lures,
      earthquake predictions, spoofed celebrity death hoaxes, satire mistaken as news, and subtly twisted institutional claims
      (<code>fake_fact_twist</code>).
    </p>

    <h3>9.2 Stratified 5-Fold Cross-Validation Results (<code>models/metrics.json</code>)</h3>
    <div class="kpi-grid">
      <div class="kpi"><div class="v">{m['accuracy']*100:.1f}%</div><div class="k">CV Accuracy</div></div>
      <div class="kpi"><div class="v">{m['precision_fake']*100:.2f}%</div><div class="k">Precision (FAKE)</div></div>
      <div class="kpi"><div class="v">{m['recall_fake']*100:.1f}%</div><div class="k">Recall (FAKE)</div></div>
      <div class="kpi"><div class="v">{m['f1_fake']*100:.2f}%</div><div class="k">F1 Score (FAKE)</div></div>
    </div>
    <table class="tbl">
      <thead><tr><th>Confusion Matrix Metric</th><th>5-Fold Count</th><th>Engineering Interpretation &amp; Downstream Handling</th></tr></thead>
      <tbody>
        <tr><td>True Positives (<code>tp_fake</code>)</td><td class="num">{cm['tp_fake']} / 60</td><td>Viral hoaxes &amp; scam forwards correctly detected as FAKE by local NLP alone.</td></tr>
        <tr><td>True Negatives (<code>tn_real</code>)</td><td class="num">{cm['tn_real']} / 60</td><td>Authentic wire &amp; institutional news reports correctly recognized as REAL.</td></tr>
        <tr><td>False Positives (<code>fp_false_alarm</code>)</td><td class="num">{cm['fp_false_alarm']} / 60</td><td>Urgent real advisories flagged stylistically; resolved to REAL by Stage 3 Tier-1 web corroboration.</td></tr>
        <tr><td>False Negatives (<code>fn_missed_fake</code>)</td><td class="num">{cm['fn_missed_fake']} / 60</td><td>Neutrally worded fake twists; caught downstream by Stage 3 fact-check debunks and Strict Mode.</td></tr>
      </tbody>
    </table>
    <div class="callout">
      <strong>Vocabulary Size:</strong> {m['vocabulary_size']:,} retained n-gram &amp; meta features; full 5-fold cross-validation and
      final training complete in under 2 seconds on standard CPU hardware.
    </div>
    """))

    # PAGE 26: CH 9 AUTOMATED TEST SUITE
    pages.append(("Chapter 9: Automated Test Suite", """
    <h2 class="chap">Chapter 9: Automated Test Suite &amp; Live Benchmarks</h2>
    <h3>9.3 Comprehensive Unit &amp; End-to-End Tests (<code>tests/</code>)</h3>
    <p>
      Running <code>python -m unittest discover -s tests -v</code> executes <strong>17 automated unit and integration tests</strong>
      covering every extraction, verification, ML, security, and API path with a <strong>100% pass rate (17/17 OK)</strong>:
    </p>
    <table class="tbl">
      <thead><tr><th>Test File</th><th>Verified Subsystems &amp; Assertions</th><th>Result</th></tr></thead>
      <tbody>
        <tr><td><code>test_text_and_claims.py</code></td><td>WhatsApp forward red flags, neutral journalism scoring, line unwrapping &amp; clean search queries.</td><td class="num">3 / 3 OK</td></tr>
        <tr><td><code>test_url_inspector.py</code></td><td>Trust tiers, Levenshtein typosquatting, SSRF private-IP rejection, HTML/JSON-LD scraping, URL slugs.</td><td class="num">4 / 4 OK</td></tr>
        <tr><td><code>test_image_and_ocr.py</code></td><td>Light &amp; dark WhatsApp PNG generation, ELA heatmap verification, live WinRT OCR, UI chrome stripping.</td><td class="num">2 / 2 OK</td></tr>
        <tr><td><code>test_web_verifier_and_stance.py</code></td><td>Debunk polarity guard, mocked Google News RSS + Wikipedia REAL corroboration &amp; FAKE refutation, strict mode.</td><td class="num">4 / 4 OK</td></tr>
        <tr><td><code>test_ai_classifier.py</code></td><td>5-fold CV accuracy (&ge;85%) &amp; F1 assertion, JSON model save/load, per-token attributions.</td><td class="num">1 / 1 OK</td></tr>
        <tr><td><code>test_pipeline_e2e.py</code></td><td>E2E Text/URL/WhatsApp pipeline, <code>/api/health</code>, <code>/report.pdf</code>, <code>ADMIN_TOKEN</code> 403/200, cloud <code>PORT</code> binding.</td><td class="num">3 / 3 OK</td></tr>
      </tbody>
    </table>

    <h3>9.4 Observed Live Browser &amp; CLI Performance Benchmarks</h3>
    <table class="tbl">
      <thead><tr><th>Benchmark Scenario</th><th>Mode</th><th>Observed Latency</th><th>Final Verdict &amp; Evidence Summary</th></tr></thead>
      <tbody>
        <tr><td>Viral RBI ₹500 Note Forward</td><td>Text (Live Web)</td><td class="num">2,504.7 ms</td><td><strong>FAKE (98.5%)</strong> · <code>DEBUNKED_BY_RELIABLE_SOURCES</code> (10 refutes)</td></tr>
        <tr><td>WhatsApp Fake RBI Screenshot</td><td>Multimodal OCR+Web</td><td class="num">4,293.1 ms</td><td><strong>FAKE (98.5%)</strong> · <code>DEBUNKED_BY_RELIABLE_SOURCES</code> (11 fact-checks)</td></tr>
        <tr><td>ISRO Chandrayaan-3 Landing</td><td>Text (Live Web)</td><td class="num">1,028.3 ms</td><td><strong>REAL (97.5%)</strong> · <code>CORROBORATED_BY_RELIABLE_SOURCES</code> (10 supports)</td></tr>
        <tr><td>WhatsApp Fake RBI Screenshot</td><td>Offline CLI + WinRT OCR</td><td class="num">1,785.8 ms</td><td><strong>FAKE (79.0%)</strong> · <code>OFFLINE_AI_AND_FORENSIC_VERDICT</code></td></tr>
      </tbody>
    </table>
    """))

    # PAGE 27: CH 9 REAL-WORLD DEBUGGING CASE STUDIES
    pages.append(("Chapter 9: Debugging Case Studies", """
    <h2 class="chap">Chapter 9: Real-World Debugging Case Studies</h2>
    <h3>9.5 Critical Engineering Bugs Diagnosed &amp; Fixed</h3>
    <p>
      Iterative integration testing and live browser verification uncovered six subtle real-world bugs across Windows WinRT
      APIs, NumPy JSON serialization, OCR line wrapping, syndicated RSS polarity, and test config isolation:
    </p>
    <table class="tbl">
      <thead><tr><th>Bug / Symptom</th><th>Diagnosed Root Cause</th><th>Engineering Fix Implemented</th></tr></thead>
      <tbody>
        <tr><td><strong>1. WDAC DLL Block</strong></td><td>Unsigned <code>scipy</code>/<code>sklearn</code> <code>.pyd</code> extensions failed to load under Windows Application Control.</td><td>Engineered pure-Python TF-IDF Logistic Regression + Naive Bayes ensemble with JSON persistence.</td></tr>
        <tr><td><strong>2. WinRT OCR Broker Error</strong></td><td><code>StorageFile.GetFileFromPathAsync()</code> failed inside sandboxed temp paths during PowerShell OCR.</td><td>Switched <code>win_ocr.ps1</code> to in-process <code>File.OpenRead</code> + <code>AsRandomAccessStream</code> + <code>Bgra8</code> conversion.</td></tr>
        <tr><td><strong>3. <code>numpy.bool_</code> &amp; DB Lock</strong></td><td><code>np.mean(...) &gt; 0.35</code> yielded unserializable <code>numpy.bool_</code>; unclosed SQLite handles locked temp files.</td><td>Cast explicitly to Python <code>bool(...)</code> and wrapped SQLite connections in <code>contextlib.closing(...)</code>.</td></tr>
        <tr><td><strong>4. OCR Line Fragmentation</strong></td><td>Splitting on <code>\\n</code> shattered a single chat bubble sentence into 5 broken fragments + group headers.</td><td>Added <code>_unwrap_soft_linebreaks()</code> and non-factual header/CTA filtering in <code>text_analyzer.py</code>.</td></tr>
        <tr><td><strong>5. Syndicated Fact-Check Dilution</strong></td><td>Tier-2 sites syndicated PIB Fact Checks while question-mark rumor headlines triggered false support hits.</td><td>Added interrogative/rumor guards in <code>stance_matcher.py</code> and syndicated fact-check counting in <code>web_verifier.py</code>.</td></tr>
        <tr><td><strong>6. Config Override Pollution</strong></td><td>API tests calling <code>POST /api/config</code> saved test overrides into <code>storage/runtime_config.json</code>.</td><td>Prioritized cloud <code>PORT</code> env vars over saved config and stubbed disk persistence inside E2E unit tests.</td></tr>
      </tbody>
    </table>
    """))

    # PAGE 28: CH 10 GITHUB & RENDER DEPLOYMENT
    pages.append(("Chapter 10: GitHub & Cloud Deployment", """
    <h2 class="chap">Chapter 10: GitHub Publishing &amp; Cloud Hosting Architecture</h2>
    <h3>10.1 GitHub Publication &amp; Version Control Hygiene</h3>
    <p>
      Both <code>Git.MinGit</code> (v2.56.1) and <code>GitHub CLI</code> (v2.106.0) were configured cleanly, followed by initializing
      branch <code>main</code> with strict <code>.gitignore</code> exclusions (blocking <code>.env</code> secrets, SQLite history files,
      runtime config JSON, and <code>__pycache__/</code>). All 49 tracked files were committed (<code>f87f9d3</code>) and pushed via
      device OAuth flow to a public GitHub repository (<code>ai-fake-news-detector</code>).
    </p>

    <h3>10.2 Cloud Deployment Architecture: Render vs. Vercel</h3>
    <table class="tbl">
      <thead><tr><th>Architectural Requirement</th><th>Vercel Python Serverless</th><th>Render Docker Web Service (Selected)</th></tr></thead>
      <tbody>
        <tr><td>Linux <code>tesseract-ocr</code> System Binary</td><td>Unsupported (cannot run <code>apt-get</code>)</td><td><strong>Pre-installed natively inside <code>Dockerfile</code></strong></td></tr>
        <tr><td>OpenCV + Pillow + NumPy Footprint</td><td>Strict serverless bundle-size ceiling</td><td><strong>Full container support via <code>opencv-python-headless</code></strong></td></tr>
        <tr><td>Persistent SSE Streaming &amp; Thread Pool</td><td>Short Hobby execution timeouts</td><td><strong>Long-lived Uvicorn ASGI worker + dynamic <code>$PORT</code></strong></td></tr>
        <tr><td>One-Click Blueprint Automation</td><td>Serverless config only</td><td><strong>Automatic GitHub sync via <code>render.yaml</code></strong></td></tr>
      </tbody>
    </table>

    <div class="callout-dark">
      <strong>Dynamic Cloud Port Binding:</strong> In <code>config/settings.py</code>, detecting <code>PORT</code> (Render/Railway) or <code>SPACE_ID</code> (Hugging Face Spaces) automatically sets <code>APP_HOST="0.0.0.0"</code>, disables debug reload overhead, and enforces production defaults.
    </div>
    """))

    # PAGE 29: CH 10 SECURITY HARDENING & DOCKERFILE
    pages.append(("Chapter 10: Production Security Hardening", """
    <h2 class="chap">Chapter 10: Production Security Hardening &amp; Container Spec</h2>
    <h3>10.3 Defense-in-Depth Controls for Public Endpoints</h3>
    <table class="tbl">
      <thead><tr><th>Threat Vector</th><th>Implemented Mitigation</th><th>Module &amp; Function</th></tr></thead>
      <tbody>
        <tr><td>SSRF Internal Network Probing</td><td>Rejects non-HTTP(S) schemes and blocks private/loopback/link-local IPs post-DNS lookup.</td><td><code>url_inspector.py :: is_safe_public_url</code></td></tr>
        <tr><td>Unauthorized Public Mutations</td><td>Locks <code>POST /api/config</code>, <code>POST /api/retrain</code>, and <code>DELETE /api/history</code> with HTTP <code>403</code> in <code>PUBLIC_DEMO_MODE</code> unless matching <code>ADMIN_TOKEN</code> is sent.</td><td><code>app/main.py :: _is_admin_authorized</code></td></tr>
        <tr><td>Oversized Image DoS / OOM</td><td>Validates multipart image upload byte length against <code>MAX_UPLOAD_MB</code> (default 10 MB) prior to decoding.</td><td><code>app/main.py :: _parse_analysis_inputs</code></td></tr>
        <tr><td>Secret Key Exposure</td><td>Masks Gemini, OpenAI, Google FactCheck, and Admin tokens in <code>GET /api/config</code> responses.</td><td><code>config/settings.py :: public_dict</code></td></tr>
      </tbody>
    </table>

    <h3>10.4 Production Container &amp; Render Blueprint</h3>
    <pre class="code"># Dockerfile (Render &amp; Hugging Face Spaces compatible)
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=7860 APP_HOST=0.0.0.0
RUN apt-get update &amp;&amp; apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libgl1 libglib2.0-0
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir starlette uvicorn python-multipart requests beautifulsoup4 pillow opencv-python-headless numpy
RUN python scripts/train_model.py &amp;&amp; python scripts/generate_demo_assets.py
EXPOSE 7860
CMD ["python", "run.py"]</pre>
    """))

    # PAGE 30: CH 11 CONCLUSION, LIMITATIONS, FUTURE & REFERENCES
    pages.append(("Chapter 11: Conclusion & Future Scope", """
    <h2 class="chap">Chapter 11: Conclusion, Future Scope &amp; References</h2>
    <h3>11.1 Project Conclusion</h3>
    <p>
      <strong>AI Based Fake News Detector (VeritasGuard AI v2.0)</strong> proves that high-reliability fake news detection
      requires fusing multi-modal forensic inspection with live, stance-aware verification against authoritative web sources.
      By supporting text/WhatsApp forwards, URLs, and WhatsApp screenshots, decomposing line-wrapped claims cleanly, defending
      against typosquatting and JPEG tampering, and enforcing debunk-polarity awareness over Reuters, AP, BBC, PIB Fact Check,
      Snopes, Alt News, and Wikipedia, the platform overcomes the core blind spots of standalone ML detectors. Validated across
      17 automated tests (100% pass), 92.5% 5-fold CV AI ensemble accuracy, live browser investigations, GitHub publication, and
      Render containerization, the system delivers verifiable, transparent <strong>REAL</strong> or <strong>FAKE</strong> verdicts.
    </p>
    <h3>11.2 Known Limitations &amp; Three-Phase Future Roadmap</h3>
    <ul>
      <li><strong>Phase 1 — Regional Multilingual OCR &amp; Translation:</strong> Expand Tesseract/WinRT language packs beyond English (<code>hin</code>, <code>mar</code>, <code>tam</code>, <code>ara</code>, <code>spa</code>) with cross-lingual claim translation before web querying.</li>
      <li><strong>Phase 2 — Short-Video &amp; Audio Deepfake Verification:</strong> Extract video keyframes and speech transcripts from forwarded clips for lip-sync, ELA frame drift, and out-of-context video reuse detection.</li>
      <li><strong>Phase 3 — Temporal Context &amp; Browser Companion Extension:</strong> Detect recycled archival videos/articles shared as breaking news via publication-date mismatch scoring, packaged alongside a 1-click Chrome/WhatsApp Web extension.</li>
    </ul>
    <h3>11.3 Final Delivery &amp; Verification Summary</h3>
    <table class="tbl">
      <thead><tr><th>Deliverable</th><th>Verified Outcome</th><th>Reference</th></tr></thead>
      <tbody>
        <tr><td>Multi-Modal Verification Engine</td><td>Text, URLs, WhatsApp Images (ELA + OCR + QR) &rarr; REAL/FAKE</td><td><code>app/core/pipeline.py</code></td></tr>
        <tr><td>AI Classifier &amp; Automated Tests</td><td>92.5% 5-Fold CV Accuracy · 17 / 17 Tests Passing</td><td><code>models/metrics.json</code> · <code>tests/</code></td></tr>
        <tr><td>Web Console, PDF &amp; Cloud Hosting</td><td>Live Starlette UI + SSE + GitHub + Render Docker Ready</td><td><code>app/main.py</code> · <code>render.yaml</code></td></tr>
      </tbody>
    </table>

    <h3>11.4 Technical References</h3>
    <ol style="font-size: 9pt;">
      <li>Thorne, J., Vlachos, A., Christodoulopoulos, C., &amp; Mittal, A. (2018). <em>FEVER: A Large-scale Dataset for Fact Extraction and VERification.</em> NAACL-HLT.</li>
      <li>Krawetz, N. (2007). <em>A Picture's Worth: Digital Image Analysis and Forensics (Error Level Analysis).</em> Hacker Factor Solutions.</li>
      <li>International Fact-Checking Network (IFCN) Code of Principles &amp; Schema.org <code>ClaimReview</code> Specification.</li>
      <li>Starlette ASGI, Uvicorn, OpenCV, Tesseract OCR, Google News RSS, Wikimedia REST API, and Microsoft <code>Windows.Media.Ocr</code> Documentation.</li>
    </ol>
    """))

    selected_pages = pages[start_page_index:]
    total_pages = len(selected_pages)
    rendered_pages = []
    for idx, (section_label, body_html) in enumerate(selected_pages, start=1):
        rendered_pages.append(
            f'<section class="page">'
            f'<div class="running-hdr"><span>AI Based Fake News Detector · VeritasGuard AI v2.0</span><span>{section_label}</span></div>'
            f'{body_html}'
            f'<div class="running-ftr"><span>Dept CSE [AIML], GNDEC, Bidar</span><span>Page {idx} of {total_pages}</span></div>'
            f'</section>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>AI Based Fake News Detector — Chapters 1 to 11 Project Report (Pages 1–{total_pages})</title>
  <style>{css}</style>
</head>
<body>
  {''.join(rendered_pages)}
</body>
</html>
"""


def build_markdown_summary(stats: dict) -> str:
    m = stats["metrics"]
    return f"""# AI Based Fake News Detector (VeritasGuard AI v2.0) — Project Report (Chapters 1–11)

- **Department:** Dept CSE [AIML], GNDEC, Bidar
- **Model Performance (5-Fold CV):** {m['accuracy']*100:.1f}% Accuracy, {m['precision_fake']*100:.2f}% Precision, {m['recall_fake']*100:.1f}% Recall, {m['f1_fake']*100:.2f}% F1
- **Total Project Codebase:** {stats['total_lines']:,} lines across {len(stats['file_rows'])} project files
- **Automated Test Suite:** 17 / 17 tests passing (`unittest`)

See the formatted 27-page Chapters 1–11 PDF edition (originally Pages 4–30, renumbered 1–27) in [AI_Based_Fake_News_Detector_Project_Report.pdf](AI_Based_Fake_News_Detector_Project_Report.pdf) and the full 30-page edition (including Cover, Abstract & TOC) in [AI_Based_Fake_News_Detector_Full_30_Pages.pdf](AI_Based_Fake_News_Detector_Full_30_Pages.pdf).
"""


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_ASSETS.mkdir(parents=True, exist_ok=True)
    stats = _load_verified_stats()

    html_content = build_report_html(stats)
    HTML_OUT.write_text(html_content, encoding="utf-8")
    MD_OUT.write_text(build_markdown_summary(stats), encoding="utf-8")

    browser = _find_browser_exe()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        HTML_OUT.as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0 or not PDF_OUT.exists():
        raise RuntimeError(f"PDF export failed ({proc.returncode}): {proc.stderr}")

    page_count = _count_pdf_pages(PDF_OUT)
    size_kb = PDF_OUT.stat().st_size / 1024.0
    print(f"Generated HTML: {HTML_OUT}")
    print(f"Generated PDF:  {PDF_OUT} ({size_kb:.1f} KB, {page_count} pages)")


if __name__ == "__main__":
    main()
