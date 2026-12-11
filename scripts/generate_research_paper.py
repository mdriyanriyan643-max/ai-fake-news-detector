"""Generate a college-template Research Paper Publication PDF (<= 7 pages) for the AI Based Fake News Detector mini project."""

from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
HTML_OUT = DOCS_DIR / "AI_Based_Fake_News_Detector_Research_Paper.html"
PDF_OUT = DOCS_DIR / "AI_Based_Fake_News_Detector_Research_Paper.pdf"

CHROME_PATHS = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
)

INSTITUTION = "Dept CSE [AIML], GNDEC, Bidar"
MAX_PAGES = 7


def _find_browser() -> Path:
    for candidate in CHROME_PATHS:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("Neither Chrome nor Edge headless browser was found.")


def _count_pdf_pages(pdf_path: Path) -> int:
    raw = pdf_path.read_bytes()
    counts = [int(m) for m in re.findall(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", raw)]
    if counts:
        return max(counts)
    return len(re.findall(rb"/Type\s*/Page(?!s)\b", raw))


def _page_shell(page_num: int, total_pages: int, body_html: str) -> str:
    return f"""
    <section class="paper-page">
      <main class="page-body">
        {body_html}
      </main>
      <footer class="page-footer">
        <span class="pf-left">{html.escape(INSTITUTION)}</span>
        <span class="pf-right">{page_num}</span>
      </footer>
    </section>
    """


def _fig1_architecture_svg() -> str:
    return """
    <figure class="paper-figure">
      <div class="svg-box">
        <svg viewBox="0 0 760 228" xmlns="http://www.w3.org/2000/svg" width="100%" height="auto" role="img" aria-label="Module Interfacing and Multimodal Architecture Diagram">
          <defs>
            <marker id="arrDark" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#0a1628"/>
            </marker>
          </defs>
          <rect x="2" y="2" width="756" height="224" rx="6" fill="#f8fafc" stroke="#0a1628" stroke-width="1.5"/>

          <!-- Input Modalities -->
          <rect x="18" y="22" width="144" height="44" rx="4" fill="#eef4ff" stroke="#1e3a8a" stroke-width="1.4"/>
          <text x="90" y="40" fill="#0a1628" font-size="11" font-weight="700" text-anchor="middle">Raw News / Text</text>
          <text x="90" y="55" fill="#1e293b" font-size="9" text-anchor="middle">SMS &amp; Viral Forwards</text>

          <rect x="18" y="92" width="144" height="44" rx="4" fill="#eef4ff" stroke="#1e3a8a" stroke-width="1.4"/>
          <text x="90" y="110" fill="#0a1628" font-size="11" font-weight="700" text-anchor="middle">Article / News URL</text>
          <text x="90" y="125" fill="#1e293b" font-size="9" text-anchor="middle">SSRF Guard &amp; HTML Meta</text>

          <rect x="18" y="162" width="144" height="44" rx="4" fill="#fff7ed" stroke="#9a3412" stroke-width="1.4"/>
          <text x="90" y="180" fill="#0a1628" font-size="11" font-weight="700" text-anchor="middle">Screenshot / Image</text>
          <text x="90" y="195" fill="#1e293b" font-size="9" text-anchor="middle">WhatsApp PNG / JPEG</text>

          <!-- Arrows 1 -> 2 -->
          <line x1="162" y1="44" x2="196" y2="44" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>
          <line x1="162" y1="114" x2="196" y2="114" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>
          <line x1="162" y1="184" x2="196" y2="184" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>

          <!-- Extractors -->
          <rect x="198" y="22" width="174" height="44" rx="4" fill="#ffffff" stroke="#0a1628" stroke-width="1.4"/>
          <text x="285" y="40" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">Linguistic &amp; Claim Extractor</text>
          <text x="285" y="55" fill="#334155" font-size="8.8" text-anchor="middle">5-Channel TF-IDF (6,840 Terms)</text>

          <rect x="198" y="92" width="174" height="44" rx="4" fill="#ffffff" stroke="#0a1628" stroke-width="1.4"/>
          <text x="285" y="110" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">URL Inspector &amp; Registry</text>
          <text x="285" y="125" fill="#334155" font-size="8.8" text-anchor="middle">131 Hosts · 5 Tiers · 35 Aliases</text>

          <rect x="198" y="162" width="174" height="44" rx="4" fill="#ffffff" stroke="#0a1628" stroke-width="1.4"/>
          <text x="285" y="180" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">WinRT OCR + JPEG ELA</text>
          <text x="285" y="195" fill="#334155" font-size="8.8" text-anchor="middle">EXIF Audit · QR URLs · UI Badges</text>

          <!-- Arrows 2 -> 3 -->
          <line x1="372" y1="44" x2="406" y2="66" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>
          <line x1="372" y1="114" x2="406" y2="152" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>
          <line x1="372" y1="184" x2="406" y2="168" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>

          <!-- Parallel Engines -->
          <rect x="408" y="28" width="166" height="74" rx="5" fill="#0a1628" stroke="#0a1628" stroke-width="1.4"/>
          <text x="491" y="48" fill="#7dd3fc" font-size="10.5" font-weight="700" text-anchor="middle">Hybrid AI Classifier</text>
          <text x="491" y="64" fill="#ffffff" font-size="9.2" text-anchor="middle">0.72 L2-LogReg + 0.28 NB</text>
          <text x="491" y="79" fill="#e2e8f0" font-size="8.8" text-anchor="middle">Pure Python (5-Fold CV: 92.5%)</text>
          <text x="491" y="93" fill="#cbd5e1" font-size="8.3" text-anchor="middle">Precision: 94.74% | F1: 0.9231</text>

          <rect x="408" y="122" width="166" height="76" rx="5" fill="#0a1628" stroke="#0a1628" stroke-width="1.4"/>
          <text x="491" y="142" fill="#7dd3fc" font-size="10.5" font-weight="700" text-anchor="middle">Live Web Stance Engine</text>
          <text x="491" y="158" fill="#ffffff" font-size="9" text-anchor="middle">Fact Check API · G/B News RSS</text>
          <text x="491" y="172" fill="#ffffff" font-size="9" text-anchor="middle">DuckDuckGo · Wikipedia</text>
          <text x="491" y="187" fill="#cbd5e1" font-size="8.4" text-anchor="middle">Refutes vs. 90 Reliable Portals</text>

          <!-- Arrows 3 -> 4 -->
          <line x1="574" y1="65" x2="606" y2="100" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>
          <line x1="574" y1="160" x2="606" y2="128" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrDark)"/>

          <!-- Verdict Box -->
          <rect x="608" y="42" width="134" height="142" rx="6" fill="#0f294a" stroke="#0a1628" stroke-width="1.6"/>
          <text x="675" y="64" fill="#7dd3fc" font-size="10.5" font-weight="700" text-anchor="middle">Verdict Fusion</text>
          <text x="675" y="80" fill="#ffffff" font-size="8.8" text-anchor="middle">compute_final_verdict()</text>
          <rect x="618" y="92" width="114" height="44" rx="4" fill="#ffffff"/>
          <text x="675" y="110" fill="#991b1b" font-size="10.5" font-weight="800" text-anchor="middle">REAL / FAKE</text>
          <text x="675" y="126" fill="#0a1628" font-size="8.6" font-weight="700" text-anchor="middle">Calibrated Confidence %</text>
          <text x="675" y="154" fill="#e2e8f0" font-size="8.3" text-anchor="middle">Starlette Web UI + API</text>
          <text x="675" y="168" fill="#e2e8f0" font-size="8.3" text-anchor="middle">CLI + SQLite Audit Log</text>
        </svg>
      </div>
      <figcaption>Fig:1 Interfacing and Multimodal Verification Architecture of VeritasGuard AI</figcaption>
    </figure>
    """


def _fig2_flow_diagram_svg() -> str:
    return """
    <figure class="paper-figure">
      <div class="svg-box">
        <svg viewBox="0 0 760 220" xmlns="http://www.w3.org/2000/svg" width="100%" height="auto" role="img" aria-label="System Execution Flow Block Diagram">
          <defs>
            <marker id="arrFlow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#0a1628"/>
            </marker>
          </defs>
          <rect x="2" y="2" width="756" height="216" rx="6" fill="#ffffff" stroke="#0a1628" stroke-width="1.5"/>

          <!-- Top row: Ingestion & Parallel Extraction -->
          <rect x="20" y="24" width="136" height="52" rx="5" fill="#0a1628"/>
          <text x="88" y="46" fill="#ffffff" font-size="10.5" font-weight="700" text-anchor="middle">User Input Stage</text>
          <text x="88" y="62" fill="#cbd5e1" font-size="8.6" text-anchor="middle">Text / Article URL / Image</text>

          <line x1="156" y1="50" x2="188" y2="50" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <rect x="190" y="24" width="160" height="52" rx="5" fill="#eef4ff" stroke="#0a1628" stroke-width="1.4"/>
          <text x="270" y="45" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">Signal Preprocessing</text>
          <text x="270" y="61" fill="#1e293b" font-size="8.6" text-anchor="middle">WinRT OCR / SSRF Check</text>

          <line x1="350" y1="50" x2="384" y2="50" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <rect x="386" y="24" width="166" height="52" rx="5" fill="#eef4ff" stroke="#0a1628" stroke-width="1.4"/>
          <text x="469" y="45" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">Feature &amp; Claim Prep</text>
          <text x="469" y="61" fill="#1e293b" font-size="8.6" text-anchor="middle">TF-IDF Vector &amp; ELA Diff</text>

          <line x1="552" y1="50" x2="586" y2="50" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <rect x="588" y="24" width="152" height="52" rx="5" fill="#0f294a"/>
          <text x="664" y="45" fill="#7dd3fc" font-size="10.5" font-weight="700" text-anchor="middle">5-Provider Web Search</text>
          <text x="664" y="61" fill="#ffffff" font-size="8.6" text-anchor="middle">Fact Check &amp; News Feeds</text>

          <!-- Connector down to Bottom row -->
          <line x1="664" y1="76" x2="664" y2="122" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <!-- Bottom row (Right -> Left / Logical Decision flow) -->
          <rect x="564" y="124" width="176" height="66" rx="5" fill="#f8fafc" stroke="#0a1628" stroke-width="1.4"/>
          <text x="652" y="146" fill="#0a1628" font-size="10.5" font-weight="700" text-anchor="middle">Stance &amp; Tier Scoring</text>
          <text x="652" y="162" fill="#334155" font-size="8.6" text-anchor="middle">Refutes vs. Supports</text>
          <text x="652" y="177" fill="#334155" font-size="8.4" text-anchor="middle">Across 131 Classified Domains</text>

          <line x1="564" y1="157" x2="522" y2="157" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <rect x="296" y="124" width="224" height="66" rx="5" fill="#0a1628"/>
          <text x="408" y="146" fill="#7dd3fc" font-size="10.5" font-weight="700" text-anchor="middle">Decision Fusion &amp; Overrides</text>
          <text x="408" y="162" fill="#ffffff" font-size="8.6" text-anchor="middle">Weighted Score + Fact-Check Override</text>
          <text x="408" y="177" fill="#e2e8f0" font-size="8.4" text-anchor="middle">Offline Fallback Capped at 84.0%</text>

          <line x1="296" y1="157" x2="254" y2="157" stroke="#0a1628" stroke-width="1.6" marker-end="url(#arrFlow)"/>

          <rect x="20" y="124" width="232" height="66" rx="5" fill="#f0fdf4" stroke="#166534" stroke-width="1.6"/>
          <text x="136" y="145" fill="#0a1628" font-size="10.5" font-weight="800" text-anchor="middle">Final Report &amp; Persistence</text>
          <text x="136" y="161" fill="#166534" font-size="9.2" font-weight="700" text-anchor="middle">REAL / FAKE + Evidence URLs</text>
          <text x="136" y="177" fill="#1e293b" font-size="8.5" text-anchor="middle">SSE Stream + SQLite (history.db)</text>
        </svg>
      </div>
      <figcaption>Fig 2: Block and Flow Diagram of VeritasGuard AI Verification Engine</figcaption>
    </figure>
    """


def build_html() -> str:
    p1 = (
        """
    <div class="title-header">
      <h1 class="paper-title">AI BASED FAKE NEWS DETECTOR (VERITASGUARD AI)</h1>
      <div class="authors-block">
        <p class="authors-names">XYZ<sup>1</sup> , ABC<sup>2</sup></p>
        <p class="affil-line"><sup>1</sup>Assistant Professor, """
        + html.escape(INSTITUTION)
        + """</p>
        <p class="affil-line"><sup>2</sup>Student, """
        + html.escape(INSTITUTION)
        + """</p>
        <p class="emails-line"><a href="mailto:xyz@gmail.com">xyz@gmail.com</a> , <a href="mailto:abc@gmail.com">abc@gmail.com</a></p>
        <p class="project-urls-line">
          <strong>Portal:</strong> <a href="http://127.0.0.1:8088">http://127.0.0.1:8088</a> ·
          <strong>Paper PDF:</strong> <a href="http://127.0.0.1:8088/paper.pdf">/paper.pdf</a> ·
          <strong>GitHub:</strong> <a href="https://github.com/mdriyanriyan643-max/ai-fake-news-detector">github.com/mdriyanriyan643-max/ai-fake-news-detector</a><br/>
          <strong>Render Cloud Blueprint:</strong> <a href="https://render.com/deploy?repo=https://github.com/mdriyanriyan643-max/ai-fake-news-detector">https://render.com/deploy?repo=https://github.com/mdriyanriyan643-max/ai-fake-news-detector</a>
        </p>
      </div>
    </div>

    <div class="abstract-section">
      <div class="abs-heading">ABSTRACT</div>
      <p class="abs-text">This project presents the design and implementation of an <strong>AI Based Fake News Detector (VeritasGuard AI v2.0)</strong> aimed at identifying fabricated news articles, deceptive social media forwards, and altered image screenshots. Digital misinformation frequently circulates across encrypted chat groups in clean visual cards or short text headlines that evade traditional text-only machine learning classifiers. To overcome both modality blindness and compiled numerical-library restrictions, the developed system integrates a pure-Python five-channel TF-IDF hybrid ensemble combining L2-regularized Logistic Regression (weight 0.72) and Multinomial Naive Bayes (weight 0.28) over a 6,840-token vocabulary. For image inputs, native Windows WinRT Optical Character Recognition (with Tesseract and Vision LLM fallback) extracts embedded claims concurrently with JPEG Error Level Analysis (ELA), EXIF auditing, and QR URL extraction. Extracted claims and URLs are cross-verified live across five external providers—Google Fact Check Tools API, Google News RSS, Bing News RSS, DuckDuckGo, and Wikipedia—against a curated 5-tier registry of 131 domains (90 reliable news/fact-checking portals and 41 social/satire/hoax domains). Evaluated via 5-fold stratified cross-validation on a balanced 120-claim dataset, the hybrid model achieves <strong>92.5% accuracy</strong>, <strong>94.74% fake precision</strong>, and <strong>0.9231 F1-score</strong>, while all <strong>17 automated unit and end-to-end tests</strong> pass.</p>
      <p class="keywords-line"><strong>Keyword: -</strong> <em>Fake News Detection, Hybrid TF-IDF, Error Level Analysis, WinRT OCR, Stance Verification, Dept CSE [AIML].</em></p>
    </div>

    <h2 class="sec-h">1. INTRODUCTION</h2>
    <p>Today's digital information ecosystem accelerates news publication across social networks, messaging applications, and online portals at unprecedented scale. While legitimate digital journalism improves public awareness, malicious actors routinely circulate fabricated central bank notices, pseudo-medical remedies, and sensational political hoaxes. In regional messaging networks such as WhatsApp, misleading claims are frequently shared as clean PNG or JPEG forward cards or obfuscated short web links that bypass conventional text filtering tools.</p>
    <p>Existing automated fake news classifiers typically rely exclusively on offline linguistic features trained on static datasets or depend heavily on external cloud language models. Style-only NLP models suffer from rapid temporal drift on emerging real-world events and fail when deceptive claims adopt formal bureaucratic phrasing. Meanwhile, compiled C/Fortran scientific stacks (such as SciPy) often trigger Application Control restrictions on Windows workstations and provide zero forensic visibility into image tampering or source domain reputation.</p>
    <p>To address these challenges cleanly, we developed <strong>VeritasGuard AI</strong> (<em>AI Based Fake News Detector</em>) on Starlette and Uvicorn (<code>app/main.py</code>) alongside a standalone CLI interface (<code>app/cli.py</code>). The system evaluates raw text claims, public web URLs, and uploaded screenshots through a unified multimodal verification pipeline yielding deterministic <code>REAL</code> or <code>FAKE</code> verdicts backed by verifiable source citations.</p>

    <h2 class="sec-h">2. WORKING PRINCIPLE</h2>
    <p>The VeritasGuard AI verification workflow accepts three mutually compatible modalities—raw headline text, article URLs, or image screenshots—and routes each input through dedicated feature extraction and forensic telemetry stages before decision fusion.</p>
    """
    )

    p2 = (
        """
    <p>For textual claims and normalized OCR transcripts, <code>extract_nlp_features(text)</code> in <code>app/core/ai_classifier.py</code> constructs five typed channels: word unigrams (<code>w:</code>), adjacent word bigrams (<code>w2:</code>), compact character 3-grams and 4-grams (<code>c3:</code>, <code>c4:</code> weighted 0.35), and structural clickbait indicators (<code>meta:</code>), spanning 6,840 retained vocabulary features. Each vector is L2-normalized using sublinear TF-IDF weights and scored by <code>HybridFakeNewsClassifier</code> as a weighted ensemble of L2-regularized Logistic Regression (0.72) and Complement-style Multinomial Naive Bayes (0.28):</p>
    <div class="eq-row">
      <div class="eq-center"><i>P</i><sub>AI</sub>(Fake | <b>x̂</b>) = clip<sub>[0.01, 0.99]</sub>( 0.72 · &sigma;(<i>b</i> + <b>w</b><sup>&top;</sup><b>x̂</b>) + 0.28 · <i>P</i><sub>NB</sub>(Fake | <b>x̂</b>) )</div>
      <div class="eq-label">Eq-1</div>
    </div>

    <p>Where <b>x̂</b> is the L2-normalized TF-IDF claim vector, &sigma;(·) is the sigmoid function, and gradient descent trains over 45 epochs (<code>&lambda; = 0.0008</code>) alongside Laplace-smoothed Naive Bayes (<code>&alpha; = 0.5</code>). For uploaded screenshots, <code>app/core/ocr_engine.py</code> invokes local Windows WinRT OCR (<code>app/core/win_ocr.ps1</code>) without network dependency, while <code>app/core/image_forensics.py</code> computes JPEG Error Level Analysis (ELA) residuals to assess pixel re-compression anomalies:</p>

    <div class="eq-row">
      <div class="eq-center"><i>E</i>(<i>u, v</i>) = | <i>I</i>(<i>u, v</i>) &minus; <i>I</i><sub>recomp</sub>(<i>u, v</i>) | &nbsp;&rarr;&nbsp; (&mu;<sub>E</sub>, max<sub>E</sub>, <i>r</i><sub>hot</sub>)</div>
      <div class="eq-label">Eq-2</div>
    </div>

    """
        + _fig1_architecture_svg()
        + """

    <p>When live internet access is enabled, <code>verify_claims_across_web()</code> in <code>app/core/web_verifier.py</code> queries up to five external providers (Google Fact Check Tools API, Google News RSS, Bing News RSS, DuckDuckGo, and Wikipedia) and classifies retrieved articles via <code>app/core/stance_matcher.py</code> against <code>config/trusted_sources.json</code> (17 fact-checkers, 30 Tier-1 wires/official agencies, 43 Tier-2 established publishers, 21 unverified social platforms, and 20 satire/hoax hosts). Finally, <code>compute_final_verdict()</code> fuses web stance, AI probability, linguistic signals, URL reputation, and ELA risk using adaptive weights (0.52 / 0.20 / 0.13 / 0.10 / 0.05).</p>

    <h2 class="sec-h">3. APPLICATIONS</h2>
    <p>VeritasGuard AI targets high-impact real-world misinformation scenarios across public communication, journalism, and digital safety. Major applications of the system include:</p>
    <ul class="app-list">
      <li>WhatsApp and messaging-forward screening for fabricated central bank (RBI), government, and emergency alerts</li>
      <li>Pre-publication fact-checking assistance in digital newsrooms and editorial verification desks</li>
      <li>Public health misinformation monitoring to flag unverified medical and pandemic screenshot hoaxes</li>
      <li>Phishing and typosquat URL auditing via SSRF-safe inspection and 5-tier publisher classification</li>
      <li>Offline edge forensics on Windows workstations using local WinRT OCR and pure-Python ML without external API keys</li>
      <li>Real-time automated claim verification integration through Starlette REST (<code>/api/analyze</code>) and SSE streaming endpoints</li>
      <li>Academic research and student media-literacy training on multimodal disinformation analysis</li>
    </ul>
    """
    )

    p3 = (
        """
    <h2 class="sec-h">4. FLOW DIAGRAM</h2>
    """
        + _fig2_flow_diagram_svg()
        + """
    <p>As depicted in Fig 2, incoming content passes first through modality-specific preprocessing: raw URLs undergo SSRF safety validation (<code>is_safe_public_url()</code>), Levenshtein typosquatting checks, and JSON-LD HTML extraction, whereas uploaded PNG/JPEG images undergo concurrent WinRT/Tesseract OCR transcription, QR URL decoding, EXIF header auditing, and ELA residual measurement. Claims derived from any modality are sanitized into search queries and checked in parallel by the local hybrid classifier and live web stance verifier. An ordered override cascade in <code>app/core/decision_engine.py</code> ensures explicit fact-checker debunks trigger <code>DEBUNKED_BY_RELIABLE_SOURCES</code> (FAKE up to 98.5%), Tier-1/Tier-2 agreement yields <code>CORROBORATED_BY_RELIABLE_SOURCES</code> (REAL up to 97.5%), and offline execution cleanly falls back to local AI + forensics (capped at 84.0% confidence for unverified sources).</p>

    <h2 class="sec-h">5. RESULT AND DISCUSSION</h2>
    <p>The Hybrid AI classifier was evaluated using stratified 5-fold cross-validation on <code>data/training_corpus.json</code> comprising 120 balanced claims (60 REAL verified civic/science news items and 60 FAKE viral hoaxes/scams) across 6,840 active TF-IDF features (<code>models/ai_detector_model.json</code>, version <code>2.0.0-hybrid-tfidf</code>). Across held-out folds, the pure-Python ensemble recorded <strong>92.5% accuracy</strong>, <strong>94.74% fake precision</strong>, <strong>90.0% fake recall</strong>, and <strong>0.9231 F1-score</strong> (Confusion Matrix: TP = 54, TN = 57, FP = 3, FN = 6; specificity = 95.0%). URL inspection verifies official hosts such as <a href="https://www.nasa.gov/mission/artemis/">https://www.nasa.gov/mission/artemis/</a> (<code>TIER1</code>) while flagging spoofed domains (Table 1). All <strong>17 automated unit and E2E tests</strong> (including <code>/report.pdf</code> and <code>/paper.pdf</code>) pass.</p>

    <table class="res-table">
      <caption><strong>Table 1:</strong> Cross-Validation Performance Metrics &amp; Live End-to-End Multi-Modal Benchmarks</caption>
      <thead>
        <tr>
          <th>Evaluation Benchmark / Test Scenario</th>
          <th>Execution Mode</th>
          <th>Latency / Metric</th>
          <th>Final Verdict &amp; Evidence Telemetry</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>5-Fold Stratified Cross-Validation</strong> (N = 120)</td>
          <td>Pure-Python Hybrid TF-IDF</td>
          <td>Acc: <strong>92.5%</strong> | F1: <strong>0.9231</strong></td>
          <td>Prec: 94.74% · Rec: 90.0% · TP: 54, TN: 57, FP: 3, FN: 6</td>
        </tr>
        <tr>
          <td><strong>RBI ₹500 Note Viral Forward</strong> (Text Input)</td>
          <td>Live Web API Verification</td>
          <td><strong>2,504.7 ms</strong></td>
          <td><span class="tag-fake">FAKE (98.5%)</span> · <code>DEBUNKED_BY_RELIABLE_SOURCES</code> (10 refutes)</td>
        </tr>
        <tr>
          <td><strong>Typosquatted URL</strong> (<a href="https://reuters-breaking-news.xyz/rbi-bans-500-rupee-notes-from-midnight">reuters-breaking-news.xyz/...</a>)</td>
          <td>URL Inspector + 5-Tier Registry</td>
          <td><strong>1,038.4 ms</strong></td>
          <td><span class="tag-fake">FAKE (88.0%)</span> · <code>KNOWN_HOAX_SATIRE_OR_SPOOF_DOMAIN</code> (<code>TYPOSQUAT</code>)</td>
        </tr>
        <tr>
          <td><strong>WhatsApp Fake RBI Card</strong> (PNG Screenshot)</td>
          <td>WinRT OCR + Live Web</td>
          <td><strong>4,293.1 ms</strong></td>
          <td><span class="tag-fake">FAKE (98.5%)</span> · <code>DEBUNKED_BY_RELIABLE_SOURCES</code> (11 fact-checks)</td>
        </tr>
        <tr>
          <td><strong>ISRO Chandrayaan-3 News</strong> (Text Claim)</td>
          <td>Live Web API Verification</td>
          <td><strong>1,028.3 ms</strong></td>
          <td><span class="tag-real">REAL (97.5%)</span> · <code>CORROBORATED_BY_RELIABLE_SOURCES</code> (4 T1 + 6 T2)</td>
        </tr>
        <tr>
          <td><strong>WhatsApp Fake RBI Card</strong> (Offline PNG)</td>
          <td>Offline CLI + WinRT OCR</td>
          <td><strong>1,785.8 ms</strong></td>
          <td><span class="tag-fake">FAKE (79.0%)</span> · <code>OFFLINE_AI_AND_FORENSIC_VERDICT</code></td>
        </tr>
      </tbody>
    </table>
    """
    )

    p4 = """
    <p>To illustrate forensic inspection on unedited synthetic dark-mode WhatsApp cards, Fig 3 presents the Error Level Analysis comparison between a fabricated health forward (<code>wa_fake_health_dark.png</code>) and its pixel residual map (<code>wa_dark_ela.png</code>), measuring <code>ela_mean_diff = 0.338</code>, <code>ela_max_diff = 61.333</code>, and <code>ela_hotspot_ratio = 0.023</code> (<code>tampering_risk = LOW</code>). This confirms that pixel integrity alone cannot distinguish freshly created misinformation, validating the necessity of pairing OCR extraction with live web stance verification.</p>

    <figure class="paper-figure">
      <div class="dual-img-dark">
        <div class="img-panel">
          <img src="assets/wa_fake_health_dark.png" alt="Dark WhatsApp Viral Health Hoax Screenshot"/>
          <span>(a) Dark-Mode WhatsApp Forward</span>
        </div>
        <div class="img-panel">
          <img src="assets/wa_dark_ela.png" alt="JPEG Error Level Analysis Diff Map"/>
          <span>(b) ELA Diff Map (Mean = 0.338, Max = 61.333)</span>
        </div>
      </div>
      <figcaption>Fig 3: JPEG Error Level Analysis on Synthetic Dark-Mode WhatsApp Screenshot</figcaption>
    </figure>

    <p>Fig 4 demonstrates live web-interface results across contrasting real-world cases: (a) analyzing the uploaded WhatsApp fake RBI screenshot extracts clean OCR text and identifies 11 fact-checker refutations to issue a 98.5% FAKE verdict in 4.29 s, whereas (b) verifying an authentic ISRO Chandrayaan-3 announcement confirms 4 Tier-1 and 6 Tier-2 corroborating outlets with zero contradictions to assign a 97.5% REAL verdict in 1.03 s.</p>

    <figure class="paper-figure">
      <div class="dual-img-ui">
        <div class="img-panel-light">
          <img src="assets/ui_whatsapp_ela.png" alt="Web UI Debunking WhatsApp Fake RBI Screenshot at 98.5% FAKE"/>
          <span>(a) WhatsApp PNG Debunked: FAKE (98.5%)</span>
        </div>
        <div class="img-panel-light">
          <img src="assets/ui_real_verdict.png" alt="Web UI Corroborating ISRO Chandrayaan-3 Claim at 97.5% REAL"/>
          <span>(b) ISRO Claim Verified: REAL (97.5%)</span>
        </div>
      </div>
      <figcaption>Fig 4: Live VeritasGuard AI Web Interface Output on Multimodal FAKE and REAL Inputs</figcaption>
    </figure>
    """

    p5 = """
    <h2 class="sec-h">6. CONCLUSION</h2>
    <p>The implemented <strong>AI Based Fake News Detector (VeritasGuard AI v2.0)</strong> successfully combines local machine learning, image forensics, URL reputation intelligence, and live multi-provider fact-checking inside a portable, pure-Python ASGI architecture. By pairing a 5-channel TF-IDF L2-Logistic Regression and Naive Bayes ensemble with native Windows WinRT OCR, JPEG Error Level Analysis, a 131-domain 5-tier publisher registry, and 5-provider live web stance scoring, the system achieves <strong>92.5% 5-fold cross-validation accuracy</strong>, <strong>94.74% fake precision</strong>, and <strong>17/17 passing automated tests</strong>. Live benchmarks demonstrate reliable sub-4.3-second multimodal verification even when adversarial hoaxes appear inside cleanly rendered WhatsApp screenshots with low ELA tampering markers.</p>

    <h2 class="sec-h">7. FUTURE SCOPE</h2>
    <ol class="future-list">
      <li>Regional Indic language OCR and cross-lingual fact verification covering Kannada, Hindi, Marathi, and Urdu forwards.</li>
      <li>Expanding the supervised training corpus beyond 120 samples through scheduled domain updates via <code>/api/retrain</code>.</li>
      <li>Keyframe extraction and audio transcript auditing for short-form video reels and manipulated media clips.</li>
      <li>Browser extension and chat-bot connectors displaying transparent 6-axis credibility scores directly inside user feeds.</li>
    </ol>

    <h2 class="sec-h">8. REFERENCES</h2>
    <ol class="ref-list">
      <li>G. Salton and C. Buckley, &ldquo;Term-weighting approaches in automatic text retrieval,&rdquo; <em>Information Processing &amp; Management</em>, vol. 24, no. 5, pp. 513&ndash;523, 1988. DOI: <a href="https://doi.org/10.1016/0306-4573(88)90021-0">https://doi.org/10.1016/0306-4573(88)90021-0</a></li>
      <li>H. Farid, &ldquo;Image forgery detection &mdash; A survey of pixel, format, and physics-based techniques,&rdquo; <em>IEEE Signal Processing Magazine</em>, vol. 26, no. 2, pp. 16&ndash;25, 2009. DOI: <a href="https://doi.org/10.1109/MSP.2008.931079">https://doi.org/10.1109/MSP.2008.931079</a></li>
      <li>K. Popat, S. Mukherjee, J. Str&ouml;tgen, and G. Weikum, &ldquo;Where the truth lies: Explaining the credibility of emerging claims on the web and social media,&rdquo; <em>Proc. WWW Companion</em>, 2017. DOI: <a href="https://doi.org/10.1145/3041021.3055133">https://doi.org/10.1145/3041021.3055133</a></li>
      <li>F. Pedregosa et al., &ldquo;Scikit-learn: Machine learning in Python (statistical Logistic Regression &amp; Naive Bayes foundations),&rdquo; <em>JMLR</em>, vol. 12, pp. 2825&ndash;2830, 2011. URL: <a href="https://www.jmlr.org/papers/volume12/pedregosa11a/pedregosa11a.pdf">https://www.jmlr.org/papers/volume12/pedregosa11a/pedregosa11a.pdf</a></li>
      <li>Google Developers, &ldquo;Fact Check Tools API &amp; ClaimReview Structured Schema Documentation,&rdquo; Google Search Central, 2024. URL: <a href="https://developers.google.com/fact-check/tools/api/">https://developers.google.com/fact-check/tools/api/</a></li>
      <li>Microsoft Windows SDK, &ldquo;Windows.Media.Ocr Offline Optical Character Recognition Engine Documentation,&rdquo; Microsoft Learn, 2024. URL: <a href="https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr">https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr</a></li>
      <li>Encode OSS Ltd., &ldquo;Starlette &amp; Uvicorn Asynchronous ASGI Web Framework Repository,&rdquo; GitHub, 2024. URL: <a href="https://github.com/encode/starlette">https://github.com/encode/starlette</a></li>
      <li>VeritasGuard AI Mini Project Portal, Repository &amp; Deployment (<strong>Dept CSE [AIML], GNDEC, Bidar</strong>, 2026) &mdash; GitHub: <a href="https://github.com/mdriyanriyan643-max/ai-fake-news-detector">https://github.com/mdriyanriyan643-max/ai-fake-news-detector</a> | Render Deploy: <a href="https://render.com/deploy?repo=https://github.com/mdriyanriyan643-max/ai-fake-news-detector">https://render.com/deploy?repo=https://github.com/mdriyanriyan643-max/ai-fake-news-detector</a> | Paper Endpoint: <a href="http://127.0.0.1:8088/paper.pdf">http://127.0.0.1:8088/paper.pdf</a></li>
    </ol>
    """

    total_pages = 5
    pages_html = "\n".join(
        [
            _page_shell(1, total_pages, p1),
            _page_shell(2, total_pages, p2),
            _page_shell(3, total_pages, p3),
            _page_shell(4, total_pages, p4),
            _page_shell(5, total_pages, p5),
        ]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>AI Based Fake News Detector — Paper Publication</title>
  <style>
    @page {{
      size: A4;
      margin: 0;
    }}
    * {{
      box-sizing: border-box;
    }}
    html, body {{
      margin: 0;
      padding: 0;
      background: #e2e8f0;
      color: #090d16;
      font-family: "Times New Roman", "Georgia", "Liberation Serif", serif;
      font-size: 10.6pt;
      line-height: 1.38;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}
    strong {{
      color: #000000;
    }}
    a {{
      color: #1d4ed8;
      text-decoration: underline;
      overflow-wrap: anywhere;
    }}
    code {{
      font-family: "Consolas", "Courier New", monospace;
      font-size: 8.8pt;
      background: #eef2ff;
      color: #0a1628;
      padding: 1px 3.5px;
      border-radius: 3px;
    }}
    .paper-page {{
      width: 210mm;
      height: 296.6mm;
      margin: 0 auto 10px auto;
      background: #ffffff;
      padding: 14mm 19mm 13mm 19mm;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      page-break-after: always;
      break-after: page;
      overflow: hidden;
    }}
    .paper-page:last-child {{
      page-break-after: auto;
      break-after: auto;
      margin-bottom: 0;
    }}
    @media print {{
      html, body {{
        background: #ffffff;
      }}
      .paper-page {{
        margin: 0;
      }}
    }}
    .page-body {{
      flex: 1 1 auto;
    }}
    .page-footer {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-top: 6px;
      margin-top: 8px;
      border-top: 1px solid #cbd5e1;
      font-family: "Times New Roman", serif;
      font-size: 9.5pt;
      color: #0a1628;
    }}
    .pf-left {{
      font-weight: 700;
      color: #0a1628;
    }}
    .pf-right {{
      font-weight: 700;
      color: #000000;
    }}
    /* Header & Author block matching uploaded template */
    .title-header {{
      text-align: center;
      margin-bottom: 8px;
    }}
    .paper-title {{
      margin: 0 0 6px 0;
      font-size: 16.5pt;
      font-weight: 700;
      color: #000000;
      letter-spacing: 0.02em;
    }}
    .authors-block {{
      font-size: 10.4pt;
      line-height: 1.35;
      color: #090d16;
    }}
    .authors-names {{
      margin: 0 0 2px 0;
      font-weight: 700;
    }}
    .affil-line {{
      margin: 0;
      color: #090d16;
    }}
    .emails-line {{
      margin: 2px 0 0 0;
    }}
    .emails-line a {{
      color: #1d4ed8;
      text-decoration: underline;
    }}
    .project-urls-line {{
      margin: 5px 0 0 0;
      padding: 4.5px 9px;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 4px;
      font-size: 8.9pt;
      line-height: 1.38;
      color: #0a1628;
      text-align: center;
    }}
    /* Abstract matching template */
    .abstract-section {{
      margin-bottom: 8px;
    }}
    .abs-heading {{
      text-align: center;
      font-size: 11.3pt;
      font-weight: 700;
      color: #000000;
      margin-bottom: 3px;
      letter-spacing: 0.04em;
    }}
    .abs-text {{
      margin: 0 0 5px 0;
      font-style: italic;
      text-align: justify;
      font-size: 10.2pt;
      line-height: 1.35;
      color: #090d16;
    }}
    .keywords-line {{
      margin: 0;
      padding-bottom: 4px;
      border-bottom: 1.4px solid #334155;
      font-size: 10.2pt;
      color: #000000;
    }}
    /* Numbered Headings matching college template */
    .sec-h {{
      font-size: 11.4pt;
      font-weight: 700;
      text-transform: uppercase;
      color: #0a1628;
      margin: 9px 0 5px 0;
      padding-bottom: 2px;
      border-bottom: 1.5px solid #0a1628;
    }}
    p {{
      margin: 0 0 6.5px 0;
      text-align: justify;
      color: #090d16;
    }}
    .eq-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin: 8px 0 9px 0;
      padding: 6px 12px;
      background: #f1f5f9;
      border-left: 4px solid #0a1628;
      border-radius: 3px;
    }}
    .eq-center {{
      flex: 1 1 auto;
      text-align: center;
      font-family: "Cambria Math", "Times New Roman", serif;
      font-size: 10.8pt;
      color: #000000;
    }}
    .eq-label {{
      font-weight: 700;
      color: #0a1628;
      margin-left: 12px;
    }}
    .paper-figure {{
      margin: 8px 0 10px 0;
      text-align: center;
    }}
    .paper-figure figcaption {{
      margin-top: 5px;
      font-size: 10pt;
      font-weight: 700;
      font-style: italic;
      color: #0a1628;
      text-align: center;
    }}
    .svg-box {{
      border-radius: 5px;
      overflow: hidden;
    }}
    .app-list {{
      margin: 4px 0 8px 0;
      padding-left: 26px;
    }}
    .app-list li {{
      margin-bottom: 4.5px;
      text-align: justify;
    }}
    .res-table {{
      width: 100%;
      border-collapse: collapse;
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.6pt;
      margin: 8px 0 6px 0;
      border: 1.4px solid #0a1628;
    }}
    .res-table caption {{
      caption-side: top;
      text-align: left;
      font-family: "Times New Roman", serif;
      font-size: 10pt;
      color: #0a1628;
      margin-bottom: 4px;
    }}
    .res-table thead th {{
      background: #0a1628;
      color: #ffffff;
      padding: 6px 7px;
      text-align: left;
      font-weight: 700;
    }}
    .res-table tbody td {{
      padding: 5.5px 7px;
      border-bottom: 1px solid #cbd5e1;
      color: #090d16;
      vertical-align: top;
    }}
    .res-table tbody tr:nth-child(even) td {{
      background: #f8fafc;
    }}
    .tag-fake {{
      background: #991b1b;
      color: #ffffff;
      padding: 1.5px 5px;
      border-radius: 3px;
      font-weight: 700;
      font-size: 8pt;
    }}
    .tag-real {{
      background: #166534;
      color: #ffffff;
      padding: 1.5px 5px;
      border-radius: 3px;
      font-weight: 700;
      font-size: 8pt;
    }}
    .dual-img-dark {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      background: #0a1628;
      padding: 8px;
      border-radius: 6px;
    }}
    .img-panel {{
      background: #13233d;
      border: 1px solid #334155;
      border-radius: 4px;
      padding: 6px;
      text-align: center;
    }}
    .img-panel img {{
      width: 100%;
      height: 195px;
      object-fit: contain;
      display: block;
      margin-bottom: 4px;
    }}
    .img-panel span {{
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 700;
      color: #e2e8f0;
    }}
    .dual-img-ui {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      background: #f1f5f9;
      padding: 8px;
      border: 1.4px solid #0a1628;
      border-radius: 6px;
    }}
    .img-panel-light {{
      background: #0a1628;
      border-radius: 4px;
      padding: 5px;
      text-align: center;
    }}
    .img-panel-light img {{
      width: 100%;
      height: 235px;
      object-fit: contain;
      object-position: top center;
      background: #ffffff;
      border-radius: 3px;
      display: block;
      margin-bottom: 4px;
    }}
    .img-panel-light span {{
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 700;
      color: #7dd3fc;
    }}
    .future-list {{
      margin: 4px 0 10px 0;
      padding-left: 22px;
    }}
    .future-list li {{
      margin-bottom: 5px;
      text-align: justify;
    }}
    .ref-list {{
      margin: 4px 0 0 0;
      padding-left: 24px;
      list-style: none;
      counter-reset: refc;
    }}
    .ref-list li {{
      counter-increment: refc;
      margin-bottom: 4.8px;
      text-align: justify;
      font-size: 9.75pt;
      line-height: 1.33;
      position: relative;
    }}
    .ref-list li::before {{
      content: "[" counter(refc) "] ";
      font-weight: 700;
      color: #0a1628;
      position: absolute;
      left: -24px;
    }}
  </style>
</head>
<body>
{pages_html}
</body>
</html>
"""


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    html_text = build_html()
    if "`" in html_text:
        raise RuntimeError("Literal backtick detected in generated HTML.")
    HTML_OUT.write_text(html_text, encoding="utf-8")

    browser = _find_browser()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        HTML_OUT.as_uri(),
    ]
    subprocess.run(cmd, check=True)
    pages = _count_pdf_pages(PDF_OUT)
    size_kb = PDF_OUT.stat().st_size / 1024.0
    print(f"Generated {PDF_OUT} ({size_kb:.1f} KB, {pages} pages)")
    if pages > MAX_PAGES:
        raise RuntimeError(f"Page limit exceeded: {pages} > {MAX_PAGES}")


if __name__ == "__main__":
    main()
