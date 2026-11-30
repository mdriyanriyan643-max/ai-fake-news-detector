"""Pure-Python Hybrid AI Fake News Classifier (Word+Char TF-IDF + Calibrated Logistic Regression & Complement NB)."""

from __future__ import annotations

import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

from app.core.models import AIClassifierResult

_WORD_RE = re.compile(r"[a-z0-9₹$%']{2,}")


def extract_nlp_features(text: str) -> Counter[str]:
    """Extract word 1-2 grams, character 3-4 grams, and structural cues."""
    raw = text or ""
    low = raw.lower()
    words = _WORD_RE.findall(low)
    feats: Counter[str] = Counter()

    # Word unigrams & bigrams
    for w in words:
        feats[f"w:{w}"] += 1.0
    for i in range(len(words) - 1):
        feats[f"w2:{words[i]}_{words[i + 1]}"] += 1.0

    # Character n-grams on compact normalized string (captures urgency prefixes/morphologies)
    compact = re.sub(r"\s+", " ", low).strip()
    if len(compact) >= 4:
        for n in (3, 4):
            for i in range(len(compact) - n + 1):
                gram = compact[i : i + n]
                if gram.strip():
                    feats[f"c{n}:{gram}"] += 0.35

    # Structural signals
    if "!" in raw:
        feats["meta:has_excl"] = min(3.0, float(raw.count("!")))
    long_alpha = [t for t in re.findall(r"[A-Za-z]{4,}", raw)]
    if long_alpha and sum(1 for t in long_alpha if t.isupper()) / len(long_alpha) > 0.2:
        feats["meta:high_caps"] = 1.5
    if any(p in low for p in ("forwarded", "share before", "share with all", "forward to")):
        feats["meta:forward_cta"] = 2.0
    if re.search(r"https?://|click here|link", low):
        feats["meta:link_cta"] = 1.2
    if re.search(r"\b(?:according to|report|published in|ministry|reuters|study|circular)\b", low):
        feats["meta:attribution"] = 1.5

    return feats


def _sigmoid(z: float) -> float:
    if z >= 35.0:
        return 1.0
    if z <= -35.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


class HybridFakeNewsClassifier:
    """Calibrated ensemble of L2 Logistic Regression + Multinomial Naive Bayes over TF-IDF features."""

    def __init__(self) -> None:
        self.version = "2.0.0-hybrid-tfidf"
        self.idf: dict[str, float] = {}
        self.lr_weights: dict[str, float] = {}
        self.lr_bias: float = 0.0
        self.nb_log_ratio: dict[str, float] = {}
        self.nb_prior_diff: float = 0.0
        self.is_trained: bool = False

    def _vectorize(self, text: str) -> dict[str, float]:
        tf = extract_nlp_features(text)
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for feat, count in tf.items():
            if feat not in self.idf:
                continue
            val = (1.0 + math.log(max(1.0, count))) * self.idf[feat]
            vec[feat] = val
            norm_sq += val * val
        if norm_sq > 0.0:
            inv_norm = 1.0 / math.sqrt(norm_sq)
            for k in vec:
                vec[k] *= inv_norm
        return vec

    def fit(self, texts: list[str], labels: list[int], epochs: int = 45, seed: int = 42) -> None:
        """Train IDF, L2-regularized Logistic Regression, and Complement-style NB (label 1=FAKE, 0=REAL)."""
        n_docs = len(texts)
        if n_docs == 0:
            raise ValueError("Cannot train on empty dataset")

        doc_freq: Counter[str] = Counter()
        raw_feats: list[Counter[str]] = []
        for txt in texts:
            f = extract_nlp_features(txt)
            raw_feats.append(f)
            for k in f:
                doc_freq[k] += 1

        # Keep informative features (df >= 2 or meta/word unigram)
        self.idf = {}
        for feat, df in doc_freq.items():
            if df >= 2 or feat.startswith(("w:", "meta:")):
                self.idf[feat] = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0

        # Pre-vectorize docs
        vectors: list[dict[str, float]] = []
        for f in raw_feats:
            vec: dict[str, float] = {}
            norm_sq = 0.0
            for k, count in f.items():
                if k in self.idf:
                    val = (1.0 + math.log(max(1.0, count))) * self.idf[k]
                    vec[k] = val
                    norm_sq += val * val
            if norm_sq > 0:
                inv = 1.0 / math.sqrt(norm_sq)
                for k in vec:
                    vec[k] *= inv
            vectors.append(vec)

        # 1. Train L2-regularized Logistic Regression (SGD)
        self.lr_weights = {}
        self.lr_bias = 0.0
        rng = random.Random(seed)
        indices = list(range(n_docs))
        l2_reg = 0.0008

        for epoch in range(epochs):
            lr = 0.42 / (1.0 + 0.06 * epoch)
            rng.shuffle(indices)
            for idx in indices:
                x = vectors[idx]
                y = float(labels[idx])
                logit = self.lr_bias + sum(self.lr_weights.get(k, 0.0) * v for k, v in x.items())
                pred = _sigmoid(logit)
                err = pred - y
                self.lr_bias -= lr * err
                for k, v in x.items():
                    w_old = self.lr_weights.get(k, 0.0)
                    self.lr_weights[k] = w_old - lr * (err * v + l2_reg * w_old)

        # 2. Train Multinomial Naive Bayes log-odds (alpha=0.5 smoothing)
        fake_sum: Counter[str] = Counter()
        real_sum: Counter[str] = Counter()
        total_fake_w = 0.0
        total_real_w = 0.0
        fake_docs = sum(1 for y in labels if y == 1)
        real_docs = n_docs - fake_docs

        for vec, y in zip(vectors, labels):
            if y == 1:
                for k, v in vec.items():
                    fake_sum[k] += v
                    total_fake_w += v
            else:
                for k, v in vec.items():
                    real_sum[k] += v
                    total_real_w += v

        alpha = 0.5
        vocab_size = max(1, len(self.idf))
        self.nb_log_ratio = {}
        for k in self.idf:
            p_fake = (fake_sum.get(k, 0.0) + alpha) / (total_fake_w + alpha * vocab_size)
            p_real = (real_sum.get(k, 0.0) + alpha) / (total_real_w + alpha * vocab_size)
            self.nb_log_ratio[k] = math.log(p_fake / p_real)
        self.nb_prior_diff = math.log((fake_docs + 1.0) / (real_docs + 1.0))
        self.is_trained = True

    def predict(self, text: str) -> AIClassifierResult:
        if not self.is_trained:
            return AIClassifierResult()
        vec = self._vectorize(text)
        if not vec:
            return AIClassifierResult(
                fake_probability=0.5,
                real_probability=0.5,
                predicted_label="FAKE",
                model_version=self.version,
            )

        # Logistic Regression probability
        lr_logit = self.lr_bias + sum(self.lr_weights.get(k, 0.0) * v for k, v in vec.items())
        p_lr = _sigmoid(lr_logit)

        # Naive Bayes probability (scaled log-likelihood ratio for calibration)
        nb_score = self.nb_prior_diff + sum(self.nb_log_ratio.get(k, 0.0) * v for k, v in vec.items()) * 0.45
        p_nb = _sigmoid(nb_score)

        p_fake = max(0.01, min(0.99, round(0.72 * p_lr + 0.28 * p_nb, 4)))
        p_real = round(1.0 - p_fake, 4)

        # Explainable word/meta feature attributions (skip noisy char grams in human explanation)
        contribs: list[tuple[str, float]] = []
        for k, v in vec.items():
            if k.startswith(("c3:", "c4:")):
                continue
            w = self.lr_weights.get(k, 0.0) * 0.72 + self.nb_log_ratio.get(k, 0.0) * 0.12
            impact = w * v
            label = k.split(":", 1)[1].replace("_", " ")
            contribs.append((label, round(impact, 4)))

        fake_ind = [{"token": t, "weight": val} for t, val in sorted(contribs, key=lambda x: x[1], reverse=True) if val > 0.02][:6]
        real_ind = [{"token": t, "weight": round(-val, 4)} for t, val in sorted(contribs, key=lambda x: x[1]) if val < -0.02][:6]

        return AIClassifierResult(
            fake_probability=p_fake,
            real_probability=p_real,
            predicted_label="FAKE" if p_fake >= 0.5 else "REAL",
            model_version=self.version,
            top_fake_indicators=fake_ind,
            top_real_indicators=real_ind,
        )

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": self.version,
            "idf": self.idf,
            "lr_weights": self.lr_weights,
            "lr_bias": self.lr_bias,
            "nb_log_ratio": self.nb_log_ratio,
            "nb_prior_diff": self.nb_prior_diff,
        }
        p.write_text(json.dumps(payload), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "HybridFakeNewsClassifier":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        obj = cls()
        obj.version = data.get("version", obj.version)
        obj.idf = data["idf"]
        obj.lr_weights = data["lr_weights"]
        obj.lr_bias = float(data["lr_bias"])
        obj.nb_log_ratio = data["nb_log_ratio"]
        obj.nb_prior_diff = float(data["nb_prior_diff"])
        obj.is_trained = True
        return obj


def train_and_evaluate(
    corpus_path: str | Path,
    model_output_path: str | Path,
    metrics_output_path: str | Path | None = None,
    folds: int = 5,
) -> dict[str, Any]:
    """Train model on labeled corpus, compute stratified K-fold CV metrics, and save artifacts."""
    records = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
    texts = [r["text"] for r in records]
    labels = [1 if str(r["label"]).upper() == "FAKE" else 0 for r in records]

    # Stratified K-fold cross validation
    fake_idx = [i for i, y in enumerate(labels) if y == 1]
    real_idx = [i for i, y in enumerate(labels) if y == 0]
    rng = random.Random(42)
    rng.shuffle(fake_idx)
    rng.shuffle(real_idx)

    fold_buckets: list[list[int]] = [[] for _ in range(folds)]
    for pos, idx in enumerate(fake_idx):
        fold_buckets[pos % folds].append(idx)
    for pos, idx in enumerate(real_idx):
        fold_buckets[pos % folds].append(idx)

    tp = tn = fp = fn = 0
    for f_idx in range(folds):
        val_indices = set(fold_buckets[f_idx])
        train_x = [texts[i] for i in range(len(texts)) if i not in val_indices]
        train_y = [labels[i] for i in range(len(texts)) if i not in val_indices]
        clf = HybridFakeNewsClassifier()
        clf.fit(train_x, train_y)
        for i in val_indices:
            pred = 1 if clf.predict(texts[i]).fake_probability >= 0.5 else 0
            actual = labels[i]
            if pred == 1 and actual == 1:
                tp += 1
            elif pred == 0 and actual == 0:
                tn += 1
            elif pred == 1 and actual == 0:
                fp += 1
            else:
                fn += 1

    total = max(1, tp + tn + fp + fn)
    acc = (tp + tn) / total
    prec_fake = tp / max(1, tp + fp)
    rec_fake = tp / max(1, tp + fn)
    f1_fake = 2 * prec_fake * rec_fake / max(1e-9, prec_fake + rec_fake)

    # Train final model on 100% of corpus
    final_clf = HybridFakeNewsClassifier()
    final_clf.fit(texts, labels)
    final_clf.save(model_output_path)

    metrics = {
        "model_version": final_clf.version,
        "corpus_size": len(texts),
        "fake_samples": len(fake_idx),
        "real_samples": len(real_idx),
        "cv_folds": folds,
        "accuracy": round(acc, 4),
        "precision_fake": round(prec_fake, 4),
        "recall_fake": round(rec_fake, 4),
        "f1_fake": round(f1_fake, 4),
        "confusion_matrix": {"tp_fake": tp, "tn_real": tn, "fp_false_alarm": fp, "fn_missed_fake": fn},
        "vocabulary_size": len(final_clf.idf),
    }
    if metrics_output_path:
        mp = Path(metrics_output_path)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def get_or_train_classifier(
    model_path: str | Path,
    corpus_path: str | Path,
    metrics_path: str | Path | None = None,
) -> HybridFakeNewsClassifier:
    mp = Path(model_path)
    if mp.exists():
        try:
            return HybridFakeNewsClassifier.load(mp)
        except Exception:
            pass
    train_and_evaluate(corpus_path, mp, metrics_path)
    return HybridFakeNewsClassifier.load(mp)
