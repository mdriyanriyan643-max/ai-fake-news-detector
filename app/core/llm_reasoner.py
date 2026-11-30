"""Optional grounded Multimodal LLM reasoner (Gemini, OpenAI-compatible, or Ollama)."""

from __future__ import annotations

import json
import re
from typing import Any

import requests

from app.core.models import AtomicClaim, LLMReasoningResult, WebEvidenceItem
from config.settings import AppSettings


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not m:
        raise ValueError("LLM response did not contain JSON object")
    return json.loads(m.group(0))


def run_grounded_llm_reasoning(
    claim_text: str,
    claims: list[AtomicClaim],
    evidence: list[WebEvidenceItem],
    settings: AppSettings,
) -> LLMReasoningResult:
    """Ask configured LLM to evaluate extracted claims strictly grounded in retrieved web evidence."""
    provider = (settings.llm_provider or "none").lower().strip()
    if provider == "none":
        return LLMReasoningResult(used=False, provider="none")

    ev_lines = []
    for i, ev in enumerate(evidence[:8], start=1):
        ev_lines.append(
            f"{i}. [{ev.trust_tier} | {ev.stance}] {ev.source_name} ({ev.domain}): {ev.title} -- {ev.snippet[:180]}"
        )
    ev_block = "\n".join(ev_lines) if ev_lines else "No external web evidence retrieved."
    claim_lines = "\n".join(f"- Claim {c.claim_id}: {c.text}" for c in claims[:5])

    prompt = (
        "You are an investigative fact-checker. Analyze the claim(s) below using ONLY factual logic and the retrieved "
        "evidence from reliable websites. Return ONLY valid JSON with keys: "
        '{"verdict": "REAL" or "FAKE", "confidence": 0-100 number, "reasoning": "concise 2-sentence explanation", '
        '"key_findings": ["finding 1", "finding 2"]}.\n\n'
        f"INPUT TEXT:\n{claim_text[:1800]}\n\n"
        f"ATOMIC CLAIMS:\n{claim_lines}\n\n"
        f"RETRIEVED WEB EVIDENCE:\n{ev_block}"
    )

    try:
        raw_reply = ""
        model_name = ""

        if provider == "gemini":
            if not settings.gemini_api_key:
                return LLMReasoningResult(used=False, provider="gemini", error="GEMINI_API_KEY not configured")
            model_name = settings.gemini_model
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={settings.gemini_api_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            }
            resp = requests.post(url, json=payload, timeout=25)
            resp.raise_for_status()
            raw_reply = resp.json()["candidates"][0]["content"]["parts"][0]["text"]

        elif provider == "openai":
            if not settings.openai_api_key:
                return LLMReasoningResult(used=False, provider="openai", error="OPENAI_API_KEY not configured")
            model_name = settings.openai_model
            url = settings.openai_base_url.rstrip("/") + "/chat/completions"
            headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=25)
            resp.raise_for_status()
            raw_reply = resp.json()["choices"][0]["message"]["content"]

        elif provider == "ollama":
            model_name = settings.ollama_model
            url = settings.ollama_base_url.rstrip("/") + "/api/generate"
            payload = {"model": model_name, "prompt": prompt, "stream": False, "format": "json"}
            resp = requests.post(url, json=payload, timeout=30)
            resp.raise_for_status()
            raw_reply = resp.json().get("response", "")

        else:
            return LLMReasoningResult(used=False, provider=provider, error=f"Unsupported LLM provider '{provider}'")

        parsed = _extract_json_block(raw_reply)
        verdict = "REAL" if str(parsed.get("verdict", "")).upper() == "REAL" else "FAKE"
        conf = max(50.0, min(99.0, float(parsed.get("confidence", 75.0))))
        findings = [str(f) for f in parsed.get("key_findings", [])[:5]]
        return LLMReasoningResult(
            used=True,
            provider=provider,
            model=model_name,
            verdict=verdict,
            confidence=round(conf, 1),
            reasoning=str(parsed.get("reasoning", "")).strip(),
            key_findings=findings,
        )
    except Exception as exc:
        return LLMReasoningResult(used=False, provider=provider, error=str(exc))
