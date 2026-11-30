"""Structured schemas for multi-modal analysis, web verification, and debug traces."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DebugStep:
    stage: str
    status: str  # OK | WARN | ERROR | SKIPPED
    duration_ms: float
    summary: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SourceProfile:
    url: str = ""
    final_url: str = ""
    domain: str = ""
    trust_tier: str = "UNKNOWN"  # FACT_CHECKER | TIER1 | TIER2 | SOCIAL | SATIRE_HOAX | TYPOSQUAT | UNKNOWN
    credibility_score: float = 0.5  # 0.0 (hoax) to 1.0 (tier 1)
    is_https: bool = False
    redirects: list[str] = field(default_factory=list)
    typosquat_target: str = ""
    flags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ImageForensicsResult:
    width: int = 0
    height: int = 0
    format_name: str = ""
    is_whatsapp_like: bool = False
    whatsapp_signals: list[str] = field(default_factory=list)
    forwarded_detected: bool = False
    forwarded_many_times: bool = False
    ela_mean_diff: float = 0.0
    ela_max_diff: float = 0.0
    ela_hotspot_ratio: float = 0.0
    tampering_risk: str = "LOW"  # LOW | MEDIUM | HIGH
    tampering_score: float = 0.1  # 0.0 (authentic) to 1.0 (likely manipulated)
    ela_heatmap_b64: str = ""
    qr_urls: list[str] = field(default_factory=list)
    exif_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OCRResult:
    raw_text: str = ""
    cleaned_text: str = ""
    backend_used: str = "none"
    confidence: float = 0.0
    variants_tried: list[dict[str, Any]] = field(default_factory=list)
    stripped_ui_noise: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LinguisticAnalysis:
    word_count: int = 0
    char_count: int = 0
    is_whatsapp_forward: bool = False
    sensationalism_score: float = 0.0  # 0.0 (neutral) to 1.0 (highly sensational/manipulative)
    credibility_style_score: float = 0.5  # 1.0 = journalistic style, 0.0 = hoax/clickbait style
    red_flags: list[str] = field(default_factory=list)
    positive_signals: list[str] = field(default_factory=list)
    entities: dict[str, list[str]] = field(default_factory=dict)
    urls_in_text: list[str] = field(default_factory=list)
    extraordinary_claim_detected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AtomicClaim:
    claim_id: int
    text: str
    entities: list[str] = field(default_factory=list)
    numbers: list[str] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)
    verdict: str = "UNVERIFIED"  # SUPPORTED | REFUTED | MIXED | UNVERIFIED
    support_count: int = 0
    refute_count: int = 0
    confidence: float = 0.0
    top_evidence_urls: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class WebEvidenceItem:
    source_name: str
    domain: str
    trust_tier: str
    source_weight: float
    title: str
    url: str
    snippet: str
    published_at: str = ""
    provider: str = ""  # google_news_rss | bing_news_rss | wikipedia | duckduckgo | google_factcheck | direct_site
    query_used: str = ""
    claim_id: int = 1
    relevance_score: float = 0.0
    stance: str = "NEUTRAL"  # SUPPORTS | REFUTES | NEUTRAL
    stance_confidence: float = 0.0
    stance_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AIClassifierResult:
    fake_probability: float = 0.5
    real_probability: float = 0.5
    predicted_label: str = "FAKE"
    model_version: str = "untrained"
    top_fake_indicators: list[dict[str, float | str]] = field(default_factory=list)
    top_real_indicators: list[dict[str, float | str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMReasoningResult:
    used: bool = False
    provider: str = "none"
    model: str = ""
    verdict: str = ""
    confidence: float = 0.0
    reasoning: str = ""
    key_findings: list[str] = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VerdictReport:
    analysis_id: str
    created_at: str
    input_type: str  # text | url | whatsapp_image | multimodal
    verdict: str  # REAL | FAKE
    confidence: float  # 0 to 100
    verification_status: str
    summary_explanation: str
    extracted_title: str
    extracted_text: str
    score_breakdown: dict[str, float] = field(default_factory=dict)
    claims: list[AtomicClaim] = field(default_factory=list)
    evidence: list[WebEvidenceItem] = field(default_factory=list)
    source_checks_log: list[dict[str, Any]] = field(default_factory=list)
    source_profile: SourceProfile = field(default_factory=SourceProfile)
    linguistic: LinguisticAnalysis = field(default_factory=LinguisticAnalysis)
    ai_classifier: AIClassifierResult = field(default_factory=AIClassifierResult)
    image_forensics: ImageForensicsResult | None = None
    ocr_result: OCRResult | None = None
    llm_reasoning: LLMReasoningResult = field(default_factory=LLMReasoningResult)
    debug_trace: list[DebugStep] = field(default_factory=list)
    total_duration_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
