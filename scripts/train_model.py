"""Train and evaluate the Hybrid AI Fake News Classifier on the labeled corpus."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.ai_classifier import train_and_evaluate
from config.settings import DATA_DIR, MODELS_DIR


def main() -> None:
    corpus_path = DATA_DIR / "training_corpus.json"
    model_path = MODELS_DIR / "ai_detector_model.json"
    metrics_path = MODELS_DIR / "metrics.json"
    metrics = train_and_evaluate(corpus_path, model_path, metrics_path, folds=5)
    print("Training complete! 5-fold CV evaluation metrics:")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
