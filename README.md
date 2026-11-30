# VeritasGuard AI — High-Configuration Multi-Modal Fake News Detector

VeritasGuard AI is a full-stack, high-configuration **Fake News Detection, Debugging, and Live Web Verification Platform** built in Python. It accepts **text/WhatsApp forwards**, **news URLs**, and **WhatsApp screenshot images**, thoroughly debugs and verifies claims across **reliable news websites & IFCN fact-checkers**, and delivers a calibrated final verdict: **`REAL`** or **`FAKE`**.

## Key Capabilities

1. **Multi-Modal Input Support**
   - **Text & Viral Forwards**: Detects WhatsApp chain-forward patterns (`Forwarded many times`, `share before deleted`), clickbait framing, extraordinary medical/financial claims, and extracts named entities, numbers, and dates.
   - **URL Inspector & Scraper**: Traces redirects, validates HTTPS, detects domain typosquatting/brand spoofing (e.g., `reuters-breaking-news.xyz`), classifies source credibility tiers, parses JSON-LD/OpenGraph metadata and article text, and protects against SSRF.
   - **WhatsApp Image Forensics & Multi-Pass OCR**:
     - Detects WhatsApp light/dark chat layouts and `"Forwarded"` tags.
     - Computes **Error Level Analysis (ELA)** statistics and generates a visual **ELA Tampering Heatmap**.
     - Scans embedded **QR codes** via OpenCV.
     - Extracts text using **Vision LLM** (when configured) → **Tesseract CLI** (when installed) → **Built-in Windows Native OCR (`Windows.Media.Ocr`)** across upscaled, CLAHE-enhanced, and dark-inverted passes.

2. **Analyze → Debug → Cross-Verify Pipeline**
   - Decomposes articles/forwards into **Atomic Claims** and strips hype phrasing to build targeted verification & fact-check search queries.
   - Queries multiple reliable web channels concurrently:
     - **Google News RSS** (extracts canonical publisher domains via `<source url="...">`)
     - **Targeted IFCN Fact-Checker & Wire Search** (`pib.gov.in`, `altnews.in`, `boomlive.in`, `snopes.com`, `politifact.com`, `factcheck.afp.com`, `reuters.com`, `apnews.com`, `bbc.com`)
     - **Bing News RSS**
     - **Wikipedia Search API**
     - **DuckDuckGo Web Search**
     - **Google Fact Check Tools API** (optional API key)
   - **NLI-Style Debunk Polarity Guard**: Distinguishes fact-checker debunking articles (`"PIB Fact Check: ... is FAKE"`, `"dismisses rumours as false"`) as **`REFUTES`** rather than falsely treating them as supporting coverage.

3. **Hybrid AI NLP Ensemble + Optional Multimodal LLM**
   - Pure-Python Word 1–2 gram + Char 3–4 gram TF-IDF **L2 Logistic Regression + Complement Naive Bayes** ensemble with **per-token explainability** (`top_fake_indicators` / `top_real_indicators`).
   - Optional grounded LLM verification via **Google Gemini**, **OpenAI-compatible API**, or local **Ollama**.

4. **Live Streaming Debug UI + CLI + Exportable Reports**
   - Real-time **Server-Sent Events (SSE)** pipeline progress trace, side-by-side **Original vs ELA Heatmap**, clickable reliable citations, SQLite history log, and JSON/Markdown report export.

## Quick Start

```powershell
cd C:\Users\mdars\.gemini\antigravity\scratch\ai-fake-news-detector

# 1. Train / refresh the local AI ensemble model & view 5-fold CV metrics
python scripts/train_model.py

# 2. Generate sample WhatsApp screenshot PNG fixtures for 1-click demos
python scripts/generate_demo_assets.py

# 3. Launch the Web Application (opens on http://127.0.0.1:8088)
python run.py
```

### CLI Usage

```powershell
# Verify text with full debug trace
python run.py verify --text "URGENT: RBI banned Rs 500 notes from midnight!" --debug

# Verify a news URL
python run.py verify --url "https://www.nasa.gov/mission/artemis/" --debug

# Verify a WhatsApp screenshot image
python run.py verify --image "assets/demo_whatsapp/wa_fake_rbi_forward.png" --debug
```

### Running Tests

```powershell
python -m unittest discover -s tests -v
```
