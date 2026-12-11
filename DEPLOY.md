# Publishing VeritasGuard AI on GitHub & Deploying Live

## 1. Publish Repository to GitHub

### Option A — Using GitHub Desktop (No CLI setup required)
1. Open **GitHub Desktop**.
2. Click **File → Add local repository...** and choose:
   `C:\Users\mdars\.gemini\antigravity\scratch\ai-fake-news-detector`
3. If prompted to initialize a Git repository, click **Create a repository** (it will respect `.gitignore` automatically).
4. Write commit summary (e.g., `Initial release: VeritasGuard AI Fake News Detector`) and click **Commit to main**.
5. Click **Publish repository**, pick Public or Private, and click **Publish repository**.

### Option B — Upload Directly on GitHub.com (Browser)
1. Go to https://github.com/new and create a repository (e.g., `ai-fake-news-detector`).
2. Click **uploading an existing file** and drag the project folders (`app`, `config`, `data`, `models`, `scripts`, `assets`, `tests`, `run.py`, `Dockerfile`, `render.yaml`, `Procfile`, `requirements.txt`, `README.md`, `DEPLOY.md`, `.gitignore`, `.env.example`, `LICENSE`).
   *(Do not upload `.env`, `storage/*.db`, or `__pycache__`.)*

### Option C — Git CLI (after installing Git for Windows)
```powershell
cd C:\Users\mdars\.gemini\antigravity\scratch\ai-fake-news-detector
git init -b main
git add .
git commit -m "Initial release: VeritasGuard AI Fake News Detector"
git remote add origin https://github.com/<YOUR_USERNAME>/ai-fake-news-detector.git
git push -u origin main
```

---

## 2. Host It Live Directly From GitHub (Free Cloud Hosting)

Once your repository is on GitHub, you can deploy a permanent public `https://...` website in 2 minutes:

- **Vercel (1-Click Serverless via `vercel.json` + `api/index.py`)**:
  1. Sign in at https://vercel.com with GitHub → **Add New → Project** → import `ai-fake-news-detector`.
  2. Vercel detects `vercel.json`, `api/index.py`, and slim `requirements.txt` (~30 MB, using the built-in pure-Pillow ELA fallback and `/tmp` SQLite history).
  3. *(Optional)* Set `LLM_PROVIDER=gemini` + `GEMINI_API_KEY` (or OpenAI) in Vercel Environment Variables if you want cloud OCR on WhatsApp image uploads in serverless mode; text and URL checks work with zero keys out of the box.
- **Render.com (1-Click Blueprint via `render.yaml`)**:
  1. Sign in at https://render.com with GitHub → **New → Blueprint**.
  2. Select your `ai-fake-news-detector` repository.
  3. Render reads `render.yaml` + `Dockerfile` (with Tesseract OCR + Uvicorn) and publishes your live HTTPS URL.
- **Hugging Face Spaces (Docker SDK)**:
  1. Create a new Space at https://huggingface.co/spaces choosing **Docker (Blank)**.
  2. Push or upload this repo; `Dockerfile` exposes port `7860` with `tesseract-ocr` pre-installed.
- **Security Note for Public Hosting**:
  Set `PUBLIC_DEMO_MODE=true` (and optionally `ADMIN_TOKEN=<your-secret>`) in your cloud host environment variables to lock `/api/config`, `/api/retrain`, and `/api/history` deletion against anonymous edits.
