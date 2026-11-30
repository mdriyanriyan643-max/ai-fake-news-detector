"""Unit tests for Hybrid AI NLP Classifier training, persistence, CV accuracy, and attributions."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.ai_classifier import HybridFakeNewsClassifier, train_and_evaluate
from config.settings import DATA_DIR


class TestAIClassifier(unittest.TestCase):
    def test_training_cv_accuracy_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            model_file = Path(tmpdir) / "model.json"
            metrics_file = Path(tmpdir) / "metrics.json"
            metrics = train_and_evaluate(DATA_DIR / "training_corpus.json", model_file, metrics_file, folds=5)

            self.assertGreaterEqual(metrics["accuracy"], 0.85)
            self.assertGreaterEqual(metrics["f1_fake"], 0.85)
            self.assertTrue(model_file.exists())

            clf = HybridFakeNewsClassifier.load(model_file)
            fake_pred = clf.predict(
                "Forwarded many times: URGENT!! RBI banned Rs 500 notes tonight! Share with all groups!!"
            )
            real_pred = clf.predict(
                "According to an official statement published by Reuters, central bank officials kept interest rates steady."
            )
            self.assertEqual(fake_pred.predicted_label, "FAKE")
            self.assertEqual(real_pred.predicted_label, "REAL")
            self.assertTrue(len(fake_pred.top_fake_indicators) > 0)


if __name__ == "__main__":
    unittest.main()
