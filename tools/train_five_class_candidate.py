#!/usr/bin/env python3
"""Train an exploratory five-class HOG-SVM candidate with nested CV.

The archive has no participant/source identifiers or clinical-reference metadata.
Therefore this script can estimate image-level dataset performance only; it cannot
establish subject-independent, pediatric, webcam, or clinical performance.
The resulting artifact is saved outside models/ and is not enabled for live use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

import cv2
import joblib
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict
from sklearn.svm import SVC

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
LABELS = ("esotropia", "exotropia", "hypertropia", "hypotropia", "normal")
FOLDER_TO_LABEL = {
    "ESOTROPIA": "esotropia",
    "EXOTROPIA": "exotropia",
    "HYPERTROPIA": "hypertropia",
    "HYPOTROPIA": "hypotropia",
    "NORMAL": "normal",
}
HOG = cv2.HOGDescriptor((96, 96), (16, 16), (8, 8), (8, 8), 9)


def extract_feature(image_bytes: bytes) -> np.ndarray:
    encoded = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Unreadable image in dataset archive.")
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA)
    feature = HOG.compute(resized)
    if feature is None or feature.size != 4356:
        raise ValueError("Unexpected HOG feature dimensions.")
    return feature.reshape(-1)


def load_dataset(archive: Path):
    features, labels, digests = [], [], set()
    duplicate_count = 0
    with zipfile.ZipFile(archive) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(IMAGE_SUFFIXES):
                continue
            parts = name.split("/")
            if len(parts) < 3 or parts[0].upper() != "STRABISMUS":
                continue
            label = FOLDER_TO_LABEL.get(parts[1].upper())
            if label is None:
                continue
            image_bytes = zf.read(name)
            digest = hashlib.sha256(image_bytes).hexdigest()
            if digest in digests:
                duplicate_count += 1
            digests.add(digest)
            features.append(extract_feature(image_bytes))
            labels.append(label)
    if not features:
        raise ValueError("No images found under STRABISMUS/<CLASS>/ in the archive.")
    return np.asarray(features), np.asarray(labels), duplicate_count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_zip", type=Path)
    parser.add_argument("--report", type=Path, default=Path("reports/five_class_candidate_results.json"))
    parser.add_argument("--model-output", type=Path, default=Path("research-artifacts/five_class_hog_svm_candidate.joblib"))
    args = parser.parse_args()

    X, y, duplicate_count = load_dataset(args.dataset_zip)
    counts = Counter(y.tolist())
    if set(counts) != set(LABELS):
        raise ValueError(f"Expected all five classes; found {dict(counts)}.")
    if min(counts.values()) < 5:
        raise ValueError("Each class needs at least five images for nested cross-validation.")

    outer_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    parameter_grid = {"C": [0.1, 1, 10, 100]}
    outer_predictions = np.empty(y.shape, dtype=object)
    fold_best_parameters = []

    for fold, (train_indices, test_indices) in enumerate(outer_cv.split(X, y), start=1):
        inner_cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=100 + fold)
        search = GridSearchCV(
            SVC(kernel="rbf", gamma="scale", class_weight="balanced"),
            parameter_grid,
            scoring="f1_macro",
            cv=inner_cv,
            n_jobs=-1,
            refit=True,
        )
        search.fit(X[train_indices], y[train_indices])
        outer_predictions[test_indices] = search.predict(X[test_indices])
        fold_best_parameters.append({"fold": fold, **search.best_params_})

    prediction = outer_predictions.astype(str)
    matrix = confusion_matrix(y, prediction, labels=list(LABELS))
    report = {
        "status": "research_candidate_only",
        "dataset": {
            "images": int(len(y)),
            "class_counts": {label: int(counts[label]) for label in LABELS},
            "exact_duplicate_files_after_hash_check": int(duplicate_count),
            "participant_ids_available": False,
            "source_image_ids_available": False,
            "independent_official_test_split_available": False,
        },
        "model": {
            "features": "OpenCV HOG, grayscale 96x96, stretch resize",
            "classifier": "RBF SVC",
            "class_weight": "balanced",
            "hyperparameter_search": parameter_grid,
            "class_order": list(LABELS),
            "trained_on": "all images only after nested cross-validation evaluation",
        },
        "nested_stratified_cross_validation": {
            "outer_folds": 5,
            "inner_folds": 3,
            "selection_metric": "macro F1",
            "fold_best_parameters": fold_best_parameters,
            "accuracy": float(accuracy_score(y, prediction)),
            "balanced_accuracy": float(balanced_accuracy_score(y, prediction)),
            "macro_f1": float(f1_score(y, prediction, average="macro")),
            "confusion_matrix_order": list(LABELS),
            "confusion_matrix": matrix.tolist(),
            "per_class": classification_report(
                y, prediction, labels=list(LABELS), output_dict=True, zero_division=0
            ),
        },
        "limitations": [
            "No participant or source-image identifiers are supplied; subject-level leakage cannot be assessed.",
            "Nested cross-validation is image-level and does not establish independent-subject performance.",
            "The archive does not provide verified ophthalmologist reference labels or adjudication details.",
            "The dataset does not establish pediatric representativeness.",
            "Static dataset performance does not validate StarbSense live webcam crops or its 17-position protocol.",
            "This artifact is exploratory only and must not diagnose or rule out an eye condition.",
        ],
    }

    final_search = GridSearchCV(
        SVC(kernel="rbf", gamma="scale", class_weight="balanced"),
        parameter_grid,
        scoring="f1_macro",
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=2026),
        n_jobs=-1,
        refit=True,
    )
    final_search.fit(X, y)
    if list(map(str, final_search.best_estimator_.classes_)) != list(LABELS):
        raise ValueError("Estimator class order does not match the API's five-class contract.")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": final_search.best_estimator_,
            "feature": "OpenCV HOG, grayscale 96x96, stretch resize",
            "labels": list(LABELS),
            "input": "one static, pre-cropped eye-pair image",
            "best_parameters": final_search.best_params_,
            "limitations": "Exploratory static-image candidate only; not validated for webcam, pediatric, or clinical use.",
        },
        args.model_output,
    )
    print(json.dumps({
        "nested_cv": report["nested_stratified_cross_validation"],
        "final_model_parameters": final_search.best_params_,
        "report": str(args.report),
        "model": str(args.model_output),
    }, indent=2))


if __name__ == "__main__":
    main()
