"""High-configuration typed settings manager with .env & runtime persistence."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
STORAGE_DIR = BASE_DIR / "storage"
ASSETS_DIR = BASE_DIR / "assets"
IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
RUNTIME_CONFIG_PATH = (
    Path(tempfile.gettempdir()) / "veritasguard_runtime_config.json"
    if IS_VERCEL
    else STORAGE_DIR / "runtime_config.json"
)
TRUSTED_SOURCES_PATH = CONFIG_DIR / "trusted_sources.json"


def _parse_bool(value: str | bool | None, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | int | None, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_float(value: str | float | None, default: float) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_dotenv_file(env_path: Path | None = None) -> dict[str, str]:
    """Read key=value pairs from .env without external dependencies."""
    path = env_path or (BASE_DIR / ".env")
    loaded: dict[str, str] = {}
    if not path.exists():
        return loaded
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            loaded[key] = val
            os.environ.setdefault(key, val)
    return loaded


@dataclass
class AppSettings:
    """Central configuration for all VeritasGuard AI engines."""

    # Server
    app_host: str = "127.0.0.1"
    app_port: int = 8088
    app_debug: bool = True
    log_level: str = "INFO"
    public_demo_mode: bool = False
    admin_token: str = ""
    max_upload_mb: int = 10

    # Verification behavior
    enable_live_web_verification: bool = True
    web_request_timeout_sec: int = 8
    web_max_sources_per_claim: int = 12
    max_atomic_claims: int = 5
    enable_typosquat_detection: bool = True
    enable_image_ela_forensics: bool = True
    strict_fact_check_mode: bool = True

    # OCR
    ocr_backend: str = "auto"  # auto | windows_ocr | tesseract | vision_llm
    tesseract_cmd: str = ""
    ocr_languages: str = "eng"

    # Optional LLM / Vision reasoning
    llm_provider: str = "none"  # none | gemini | openai | ollama
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2-vision"

    # Google Fact Check API
    google_factcheck_api_key: str = ""

    # Fusion Weights
    weight_web_verification: float = 0.52
    weight_ai_classifier: float = 0.20
    weight_linguistic_signals: float = 0.13
    weight_source_forensics: float = 0.10
    weight_image_forensics: float = 0.05

    # Internal path metadata
    model_path: str = str(MODELS_DIR / "ai_detector_model.json")
    metrics_path: str = str(MODELS_DIR / "metrics.json")
    db_path: str = str(STORAGE_DIR / "history.db")

    def normalized_weights(self) -> dict[str, float]:
        raw = {
            "web": max(0.0, self.weight_web_verification),
            "ai": max(0.0, self.weight_ai_classifier),
            "linguistic": max(0.0, self.weight_linguistic_signals),
            "source": max(0.0, self.weight_source_forensics),
            "image": max(0.0, self.weight_image_forensics),
        }
        total = sum(raw.values())
        if total <= 0:
            return {"web": 0.52, "ai": 0.20, "linguistic": 0.13, "source": 0.10, "image": 0.05}
        return {k: v / total for k, v in raw.items()}

    def public_dict(self) -> dict[str, Any]:
        """Return settings with secrets masked for UI/API inspection."""
        data = asdict(self)
        for secret_key in ("gemini_api_key", "openai_api_key", "google_factcheck_api_key", "admin_token"):
            val = data.get(secret_key, "")
            data[f"{secret_key}_configured"] = bool(val)
            if val:
                data[secret_key] = f"{val[:4]}...{val[-4:]}" if len(val) > 10 else "****"
        return data

    def save_runtime_overrides(self) -> None:
        cfg_path = (
            Path(tempfile.gettempdir()) / "veritasguard_runtime_config.json"
            if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
            else RUNTIME_CONFIG_PATH
        )
        try:
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass

    def apply_updates(self, updates: dict[str, Any]) -> None:
        bool_fields = {
            "app_debug",
            "enable_live_web_verification",
            "enable_typosquat_detection",
            "enable_image_ela_forensics",
            "strict_fact_check_mode",
        }
        int_fields = {
            "app_port",
            "web_request_timeout_sec",
            "web_max_sources_per_claim",
            "max_atomic_claims",
        }
        float_fields = {
            "weight_web_verification",
            "weight_ai_classifier",
            "weight_linguistic_signals",
            "weight_source_forensics",
            "weight_image_forensics",
        }
        str_fields = {
            "app_host",
            "log_level",
            "ocr_backend",
            "tesseract_cmd",
            "ocr_languages",
            "llm_provider",
            "gemini_api_key",
            "gemini_model",
            "openai_api_key",
            "openai_base_url",
            "openai_model",
            "ollama_base_url",
            "ollama_model",
            "google_factcheck_api_key",
        }
        for key, value in updates.items():
            if key in bool_fields:
                setattr(self, key, _parse_bool(value, getattr(self, key)))
            elif key in int_fields:
                setattr(self, key, _parse_int(value, getattr(self, key)))
            elif key in float_fields:
                setattr(self, key, _parse_float(value, getattr(self, key)))
            elif key in str_fields:
                # Ignore masked secrets sent back unchanged from UI
                val_str = str(value).strip()
                if key.endswith("_api_key") and ("..." in val_str or val_str == "****"):
                    continue
                setattr(self, key, val_str)
        self.web_request_timeout_sec = max(2, min(30, self.web_request_timeout_sec))
        self.web_max_sources_per_claim = max(3, min(30, self.web_max_sources_per_claim))
        self.max_atomic_claims = max(1, min(10, self.max_atomic_claims))
        self.save_runtime_overrides()


def load_settings() -> AppSettings:
    """Load settings from defaults -> .env -> environment -> runtime_config.json."""
    load_dotenv_file()
    is_vercel = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
    cloud_port = os.getenv("PORT") or ("7860" if os.getenv("SPACE_ID") else "")
    default_host = "0.0.0.0" if (cloud_port or is_vercel) else "127.0.0.1"
    resolved_port = _parse_int(cloud_port or os.getenv("APP_PORT"), 8088)
    default_db_path = (
        os.getenv("DB_PATH")
        or (str(Path(tempfile.gettempdir()) / "veritasguard_history.db") if is_vercel else str(STORAGE_DIR / "history.db"))
    )
    s = AppSettings(
        app_host=os.getenv("APP_HOST", default_host),
        app_port=resolved_port,
        app_debug=_parse_bool(os.getenv("APP_DEBUG"), not (bool(cloud_port) or is_vercel)),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        public_demo_mode=_parse_bool(os.getenv("PUBLIC_DEMO_MODE"), is_vercel),
        db_path=default_db_path,
        admin_token=os.getenv("ADMIN_TOKEN", ""),
        max_upload_mb=max(1, _parse_int(os.getenv("MAX_UPLOAD_MB"), 10)),
        enable_live_web_verification=_parse_bool(os.getenv("ENABLE_LIVE_WEB_VERIFICATION"), True),
        web_request_timeout_sec=_parse_int(os.getenv("WEB_REQUEST_TIMEOUT_SEC"), 8),
        web_max_sources_per_claim=_parse_int(os.getenv("WEB_MAX_SOURCES_PER_CLAIM"), 12),
        max_atomic_claims=_parse_int(os.getenv("MAX_ATOMIC_CLAIMS"), 5),
        enable_typosquat_detection=_parse_bool(os.getenv("ENABLE_TYPOSQUAT_DETECTION"), True),
        enable_image_ela_forensics=_parse_bool(os.getenv("ENABLE_IMAGE_ELA_FORENSICS"), True),
        strict_fact_check_mode=_parse_bool(os.getenv("STRICT_FACT_CHECK_MODE"), True),
        ocr_backend=os.getenv("OCR_BACKEND", "auto"),
        tesseract_cmd=os.getenv("TESSERACT_CMD", ""),
        ocr_languages=os.getenv("OCR_LANGUAGES", "eng"),
        llm_provider=os.getenv("LLM_PROVIDER", "none"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.2-vision"),
        google_factcheck_api_key=os.getenv("GOOGLE_FACTCHECK_API_KEY", ""),
        weight_web_verification=_parse_float(os.getenv("WEIGHT_WEB_VERIFICATION"), 0.52),
        weight_ai_classifier=_parse_float(os.getenv("WEIGHT_AI_CLASSIFIER"), 0.20),
        weight_linguistic_signals=_parse_float(os.getenv("WEIGHT_LINGUISTIC_SIGNALS"), 0.13),
        weight_source_forensics=_parse_float(os.getenv("WEIGHT_SOURCE_FORENSICS"), 0.10),
        weight_image_forensics=_parse_float(os.getenv("WEIGHT_IMAGE_FORENSICS"), 0.05),
    )
    runtime_cfg = (
        Path(tempfile.gettempdir()) / "veritasguard_runtime_config.json"
        if is_vercel
        else RUNTIME_CONFIG_PATH
    )
    if runtime_cfg.exists():
        try:
            saved = json.loads(runtime_cfg.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                for key, val in saved.items():
                    if hasattr(s, key) and key not in {"model_path", "metrics_path", "db_path"}:
                        setattr(s, key, val)
        except Exception:
            pass
    # Cloud hosting environment variables always override saved local overrides
    if cloud_port:
        s.app_port = _parse_int(cloud_port, s.app_port)
        s.app_host = os.getenv("APP_HOST", "0.0.0.0")
    if is_vercel:
        s.public_demo_mode = _parse_bool(os.getenv("PUBLIC_DEMO_MODE"), True)
        s.app_debug = _parse_bool(os.getenv("APP_DEBUG"), False)
    return s


def load_trusted_sources() -> dict[str, Any]:
    """Load the trusted source tiers and known-hoax registry."""
    if not TRUSTED_SOURCES_PATH.exists():
        return {
            "fact_checkers": [],
            "tier1_official_and_wires": [],
            "tier2_established_news": [],
            "social_unverified": [],
            "satire_and_known_hoax": [],
            "official_tld_suffixes": [],
            "high_risk_tlds": [],
            "publisher_name_aliases": {},
        }
    return json.loads(TRUSTED_SOURCES_PATH.read_text(encoding="utf-8"))
