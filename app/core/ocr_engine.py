"""Multi-backend OCR engine (Vision LLM, Tesseract CLI, and Windows Native OCR) with WhatsApp cleanup."""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import requests

from app.core.models import OCRResult
from config.settings import AppSettings

_UI_NOISE_PATTERNS = [
    re.compile(r"^\d{1,2}:\d{2}(?:\s*(?:am|pm))?(?:\s*[v✓✔]{1,2})?$", re.IGNORECASE),
    re.compile(r"^(?:type a message|message|yesterday|today|read more|show more|search|chats|status|calls)$", re.IGNORECASE),
    re.compile(r"^\d{1,3}%$"),
    re.compile(r"^(?:4g|5g|lte|wi-?fi|volte)(?:\s+\d{1,3}%)?$", re.IGNORECASE),
    re.compile(r"^[✓✔•·|<>_=~*]+$"),
    re.compile(r"^\+?\d[\d\s\-]{7,15}$"),
]


def _score_ocr_text(text: str) -> float:
    """Heuristic quality score favoring coherent alphabetic words and multi-word lines."""
    if not text.strip():
        return 0.0
    words = re.findall(r"[A-Za-z0-9\u0900-\u097F]{2,}", text)
    alpha_words = [w for w in words if any(ch.isalpha() for ch in w)]
    avg_len = sum(len(w) for w in alpha_words) / max(1, len(alpha_words))
    # Penalize gibberish symbol spam
    symbols = len(re.findall(r"[^\w\s.,!?;:'\"()\-\u20b9$%/@#]", text))
    return len(alpha_words) * min(avg_len, 7.0) - symbols * 1.5


def clean_whatsapp_ocr_text(raw_text: str) -> tuple[str, bool, bool, list[str]]:
    """Strip WhatsApp UI chrome while capturing Forwarded status signals."""
    forwarded = False
    forwarded_many = False
    stripped_noise: list[str] = []
    kept_lines: list[str] = []

    for raw_line in raw_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        low = line.lower()

        if "forwarded many times" in low:
            forwarded = True
            forwarded_many = True
            stripped_noise.append(line)
            continue
        if re.fullmatch(r"[>»\W]*forwarded[<\W]*", low) or low == "forwarded":
            forwarded = True
            stripped_noise.append(line)
            continue

        # Remove trailing timestamp attached to last line of bubble (e.g., "... share now 10:42 pm")
        cleaned_line = re.sub(r"\s+\b\d{1,2}:\d{2}\s*(?:am|pm)\b\s*[✓✔]*$", "", line, flags=re.IGNORECASE).strip()
        if cleaned_line != line:
            stripped_noise.append(line[len(cleaned_line):].strip())
            line = cleaned_line

        if not line or len(line) <= 1:
            continue
        if any(pat.match(line) for pat in _UI_NOISE_PATTERNS):
            stripped_noise.append(line)
            continue
        kept_lines.append(line)

    # De-duplicate consecutive identical lines
    deduped: list[str] = []
    for ln in kept_lines:
        if not deduped or deduped[-1] != ln:
            deduped.append(ln)

    return "\n".join(deduped).strip(), forwarded, forwarded_many, stripped_noise


def _run_windows_ocr(image_bytes: bytes) -> str:
    """Invoke built-in Windows.Media.Ocr via WinRT in PowerShell (zero external dependencies)."""
    if os.name != "nt":
        return ""
    ps_file = Path(__file__).resolve().parent / "win_ocr.ps1"
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.write(image_bytes)
    tmp.close()
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file), "-ImagePath", tmp.name],
            capture_output=True,
            text=True,
            timeout=25,
            encoding="utf-8",
            errors="ignore",
        )
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:300])
        return proc.stdout.strip()
    finally:
        try:
            Path(tmp.name).unlink(missing_ok=True)
        except Exception:
            pass


def _find_tesseract(configured_cmd: str) -> str | None:
    if configured_cmd and Path(configured_cmd).exists():
        return configured_cmd
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def _run_tesseract_cli(image_bytes: bytes, tesseract_exe: str, lang: str = "eng") -> str:
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.write(image_bytes)
    tmp.close()
    try:
        proc = subprocess.run(
            [tesseract_exe, tmp.name, "stdout", "-l", lang, "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="ignore",
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
        return ""
    finally:
        try:
            Path(tmp.name).unlink(missing_ok=True)
        except Exception:
            pass


def _run_vision_llm_ocr(image_bytes: bytes, settings: AppSettings) -> str:
    """Use configured Gemini / OpenAI / Ollama vision model to read text from WhatsApp images."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        "Transcribe ALL readable news/claim text from this image accurately, preserving headlines, "
        "numbers, dates, and whether a 'Forwarded' or 'Forwarded many times' label appears. "
        "Output only the transcribed text."
    )
    provider = settings.llm_provider.lower()
    if provider == "gemini" and settings.gemini_api_key:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": b64}},
                    ]
                }
            ]
        }
        r = requests.post(url, json=payload, timeout=25)
        r.raise_for_status()
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    if provider == "openai" and settings.openai_api_key:
        url = settings.openai_base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
        payload = {
            "model": settings.openai_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                }
            ],
            "temperature": 0.0,
        }
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    if provider == "ollama":
        url = settings.ollama_base_url.rstrip("/") + "/api/generate"
        payload = {"model": settings.ollama_model, "prompt": prompt, "images": [b64], "stream": False}
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()
        return r.json().get("response", "").strip()

    return ""


def extract_text_from_image(
    raw_image_bytes: bytes,
    variants: dict[str, bytes],
    settings: AppSettings,
) -> tuple[OCRResult, bool, bool]:
    """Run multi-pass OCR across configured backends and return cleaned WhatsApp text + forward flags."""
    errors: list[str] = []
    candidates: list[dict[str, Any]] = []
    backend = (settings.ocr_backend or "auto").lower()

    # 1. Vision LLM OCR if explicitly selected or configured in auto mode
    if backend in ("auto", "vision_llm") and settings.llm_provider.lower() in ("gemini", "openai", "ollama"):
        try:
            vtext = _run_vision_llm_ocr(raw_image_bytes, settings)
            if vtext:
                candidates.append({"backend": f"vision_llm:{settings.llm_provider}", "variant": "original", "text": vtext, "score": _score_ocr_text(vtext) * 1.25})
        except Exception as exc:
            errors.append(f"Vision LLM OCR failed: {exc}")

    # 2. Tesseract CLI if available
    tess_exe = _find_tesseract(settings.tesseract_cmd)
    if backend in ("auto", "tesseract") and tess_exe:
        for vname, vbytes in list(variants.items())[:2]:
            try:
                ttext = _run_tesseract_cli(vbytes, tess_exe, settings.ocr_languages)
                if ttext:
                    candidates.append({"backend": "tesseract", "variant": vname, "text": ttext, "score": _score_ocr_text(ttext)})
            except Exception as exc:
                errors.append(f"Tesseract ({vname}) failed: {exc}")

    # 3. Windows Native WinRT OCR across preprocessed variants
    if backend in ("auto", "windows_ocr") and os.name == "nt":
        for vname, vbytes in variants.items():
            try:
                wtext = _run_windows_ocr(vbytes)
                if wtext:
                    candidates.append({"backend": "windows_ocr", "variant": vname, "text": wtext, "score": _score_ocr_text(wtext)})
            except Exception as exc:
                errors.append(f"Windows OCR ({vname}) failed: {exc}")

    if not candidates:
        return (
            OCRResult(
                raw_text="",
                cleaned_text="",
                backend_used="none",
                confidence=0.0,
                variants_tried=[],
                errors=errors or ["No OCR backend produced readable text"],
            ),
            False,
            False,
        )

    best = max(candidates, key=lambda c: c["score"])
    raw_best = best["text"]
    cleaned, forwarded, forwarded_many, stripped = clean_whatsapp_ocr_text(raw_best)

    # Check if any other variant caught "Forwarded" banner even if best missed it
    for c in candidates:
        _, f_any, fm_any, _ = clean_whatsapp_ocr_text(c["text"])
        forwarded = forwarded or f_any
        forwarded_many = forwarded_many or fm_any

    word_cnt = len(cleaned.split())
    conf = min(0.96, round(0.45 + min(word_cnt, 35) * 0.014, 3)) if cleaned else 0.1

    summary_variants = [
        {"backend": c["backend"], "variant": c["variant"], "score": round(c["score"], 2), "chars": len(c["text"])}
        for c in candidates
    ]

    return (
        OCRResult(
            raw_text=raw_best,
            cleaned_text=cleaned,
            backend_used=f"{best['backend']} ({best['variant']})",
            confidence=conf,
            variants_tried=summary_variants,
            stripped_ui_noise=stripped,
            errors=errors,
        ),
        forwarded,
        forwarded_many,
    )
