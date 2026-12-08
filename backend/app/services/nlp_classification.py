"""TF-IDF + Logistic Regression / Linear SVM subject classification & evaluation (M4)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.services.nlp_eval_dataset import CLASSIFICATION_SAMPLES, DATASET_VERSION


@dataclass(frozen=True)
class ClassificationEvalResult:
    model_name: str
    model_version: str
    dataset_version: str
    split_strategy: str
    config: dict
    metrics: dict


@dataclass(frozen=True)
class PredictedCategory:
    category_slug: str
    confidence: float
    model_version: str


def _build_pipeline(classifier_type: str, seed: int = 42) -> Pipeline:
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=1,
        lowercase=True,
        stop_words="english",
        sublinear_tf=True,
    )
    if classifier_type == "linear_svm":
        clf = LinearSVC(random_state=seed, C=1.0)
    else:
        clf = LogisticRegression(max_iter=1000, random_state=seed, C=2.0)
    return Pipeline([("tfidf", vectorizer), ("clf", clf)])


def evaluate_classifiers(seed: int = 42) -> list[ClassificationEvalResult]:
    """Train and evaluate TF-IDF + LogReg and LinearSVC using strict work-ID splitting."""
    texts = [s.text for s in CLASSIFICATION_SAMPLES]
    labels = [s.category_slug for s in CLASSIFICATION_SAMPLES]
    groups = [s.work_id for s in CLASSIFICATION_SAMPLES]

    splitter = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=seed)
    train_idx, test_idx = next(splitter.split(texts, labels, groups=groups))

    train_works = {groups[i] for i in train_idx}
    test_works = {groups[i] for i in test_idx}
    if not train_works.isdisjoint(test_works):
        raise RuntimeError("Work-level split leakage detected between train and test sets.")

    x_train = [texts[i] for i in train_idx]
    y_train = [labels[i] for i in train_idx]
    x_test = [texts[i] for i in test_idx]
    y_test = [labels[i] for i in test_idx]
    label_order = sorted(set(labels))

    results: list[ClassificationEvalResult] = []
    for clf_type, model_name, model_version in (
        ("logistic_regression", "tfidf_logistic_regression", "tfidf-logreg-v1"),
        ("linear_svm", "tfidf_linear_svm", "tfidf-linearsvc-v1"),
    ):
        pipeline = _build_pipeline(clf_type, seed=seed)
        pipeline.fit(x_train, y_train)
        y_pred = list(pipeline.predict(x_test))

        acc = float(accuracy_score(y_test, y_pred))
        macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
        micro_f1 = float(f1_score(y_test, y_pred, average="micro", zero_division=0))
        prec, rec, f1_per, sup = precision_recall_fscore_support(
            y_test, y_pred, labels=label_order, zero_division=0
        )
        cm = confusion_matrix(y_test, y_pred, labels=label_order)

        per_class = {
            lbl: {
                "precision": round(float(prec[idx]), 4),
                "recall": round(float(rec[idx]), 4),
                "f1": round(float(f1_per[idx]), 4),
                "support": int(sup[idx]),
            }
            for idx, lbl in enumerate(label_order)
        }

        results.append(
            ClassificationEvalResult(
                model_name=model_name,
                model_version=model_version,
                dataset_version=DATASET_VERSION,
                split_strategy="stratified_group_kfold_by_work_id(n_splits=4)",
                config={
                    "ngram_range": [1, 2],
                    "sublinear_tf": True,
                    "seed": seed,
                    "train_samples": len(x_train),
                    "test_samples": len(x_test),
                    "train_works": len(train_works),
                    "test_works": len(test_works),
                },
                metrics={
                    "accuracy": round(acc, 4),
                    "macro_f1": round(macro_f1, 4),
                    "micro_f1": round(micro_f1, 4),
                    "labels": label_order,
                    "per_class": per_class,
                    "confusion_matrix": cm.tolist(),
                },
            )
        )
    return results


@lru_cache(maxsize=4)
def _get_trained_classifier(classifier_type: str) -> tuple[Pipeline, list[str], str]:
    texts = [s.text for s in CLASSIFICATION_SAMPLES]
    labels = [s.category_slug for s in CLASSIFICATION_SAMPLES]
    pipeline = _build_pipeline(classifier_type, seed=42)
    pipeline.fit(texts, labels)
    classes = list(pipeline.classes_)
    version = "tfidf-linearsvc-v1" if classifier_type == "linear_svm" else "tfidf-logreg-v1"
    return pipeline, classes, version


def predict_book_categories(
    text: str,
    *,
    classifier_type: str = "logistic_regression",
    top_k: int = 2,
    min_confidence: float = 0.14,
) -> list[PredictedCategory]:
    """Predict top subject taxonomy slugs for an authorized book/edition text."""
    clean = text.strip()
    if not clean:
        return []

    pipeline, classes, version = _get_trained_classifier(classifier_type)
    clf = pipeline.named_steps["clf"]
    if hasattr(clf, "predict_proba"):
        probs = list(pipeline.predict_proba([clean])[0])
    else:
        margins = list(pipeline.decision_function([clean])[0])
        exps = [math.exp(float(m)) for m in margins]
        total = sum(exps) or 1.0
        probs = [val / total for val in exps]

    ranked = sorted(
        zip(classes, probs, strict=True),
        key=lambda item: float(item[1]),
        reverse=True,
    )
    selected: list[PredictedCategory] = []
    for slug, score in ranked[:top_k]:
        conf = round(float(score), 4)
        if conf >= min_confidence or not selected:
            selected.append(
                PredictedCategory(category_slug=slug, confidence=conf, model_version=version)
            )
    return selected
