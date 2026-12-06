#!/usr/bin/env python3
"""Train and evaluate a research-only binary HOG-SVM candidate.

This script uses the official train/valid/test folders from the Roboflow export.
Source-image variants are grouped by class + numeric source ID for cross-validation.
The candidate is NOT a pediatric model, is NOT clinically validated, and is NOT
connected to live webcam inference.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import joblib
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.svm import SVC

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
LABELS = ("strabismus_free", "strabismus")
MODEL_LABELS = ("strabismus", "strabismus_free")
HOG = cv2.HOGDescriptor((96, 96), (16, 16), (8, 8), (8, 8), 9)


def source_group(filename: str, label: str) -> str:
    match = re.match(r"(.*?)_jpg\.rf\.", Path(filename).name)
    source_id = match.group(1) if match else Path(filename).stem
    return f"{label}:{source_id}"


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


def wilson_interval(successes: int, total: int, z: float = 1.96) -> list[float]:
    if total <= 0:
        return [0.0, 0.0]
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    margin = z * np.sqrt(proportion * (1 - proportion) / total + z * z / (4 * total * total)) / denominator
    return [float(center - margin), float(center + margin)]


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    matrix = confusion_matrix(y_true, y_pred, labels=list(LABELS))
    tn, fp, fn, tp = (int(value) for value in matrix.ravel())
    return {
        "confusion_matrix_order": ["strabismus_free", "strabismus"],
        "confusion_matrix": matrix.tolist(),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "sensitivity_strabismus": float(recall_score(y_true, y_pred, pos_label="strabismus")),
        "specificity_strabismus_free": float(recall_score(y_true, y_pred, pos_label="strabismus_free")),
        "precision_strabismus": float(precision_score(y_true, y_pred, pos_label="strabismus", zero_division=0)),
        "f1_strabismus": float(f1_score(y_true, y_pred, pos_label="strabismus", zero_division=0)),
        "wilson_95_ci": {
            "sensitivity": wilson_interval(tp, tp + fn),
            "specificity": wilson_interval(tn, tn + fp),
            "accuracy": wilson_interval(tp + tn, len(y_true)),
        },
        "counts": {"true_negative": tn, "false_positive": fp, "false_negative": fn, "true_positive": tp},
    }


def load_dataset(archive: Path):
    features, labels, splits, groups = [], [], [], []
    with zipfile.ZipFile(archive) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(IMAGE_SUFFIXES):
                continue
            parts = name.split("/")
            if len(parts) < 3 or parts[0] not in {"train", "valid", "test"}:
                continue
            split, label = parts[0], parts[1]
            if label not in LABELS:
                continue
            features.append(extract_feature(zf.read(name)))
            labels.append(label)
            splits.append(split)
            groups.append(source_group(name, label))
    if not features:
        raise ValueError("No labeled images found in the expected train/valid/test folders.")
    return np.asarray(features), np.asarray(labels), np.asarray(splits), np.asarray(groups)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_zip", type=Path)
    parser.add_argument("--report", type=Path, default=Path("reports/binary_candidate_results.json"))
    parser.add_argument("--model-output", type=Path, default=Path("research-artifacts/binary_hog_svm_candidate.joblib"))
    args = parser.parse_args()

    X, y, splits, groups = load_dataset(args.dataset_zip)
    split_groups = {name: set(groups[splits == name]) for name in ("train", "valid", "test")}
    overlaps = {
        "train_valid": len(split_groups["train"] & split_groups["valid"]),
        "train_test": len(split_groups["train"] & split_groups["test"]),
        "valid_test": len(split_groups["valid"] & split_groups["test"]),
    }
    if any(overlaps.values()):
        raise ValueError(f"Source groups cross official splits: {overlaps}")

    train_valid = np.isin(splits, ["train", "valid"])
    train = splits == "train"
    test = splits == "test"

    cv_model = SVC(C=1, kernel="rbf", gamma="scale", class_weight="balanced")
    cv_prediction = cross_val_predict(
        cv_model,
        X[train_valid],
        y[train_valid],
        groups=groups[train_valid],
        cv=StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42),
        method="predict",
    )

    candidate = SVC(C=1, kernel="rbf", gamma="scale", class_weight="balanced")
    candidate.fit(X[train], y[train])
    test_prediction = candidate.predict(X[test])

    report = {
        "status": "research_candidate_only",
        "dataset": {
            "source": "Roboflow Strabismus Eye Classification v2",
            "url": "https://universe.roboflow.com/first-training-asi3d/strabismus-eye-classification-rulhf",
            "license": "CC BY 4.0 (as stated in the supplied dataset README)",
            "images": int(len(y)),
            "class_counts": {"strabismus": int((y == "strabismus").sum()), "strabismus_free": int((y == "strabismus_free").sum())},
            "split_counts": {name: int((splits == name).sum()) for name in ("train", "valid", "test")},
            "source_groups": int(len(set(groups))),
            "source_group_counts": {name: int(len(values)) for name, values in split_groups.items()},
            "cross_split_source_group_overlaps": overlaps,
            "age_metadata_available": False,
        },
        "model": {
            "features": "OpenCV HOG, grayscale 96x96",
            "classifier": "RBF SVC",
            "C": 1,
            "class_weight": "balanced",
            "decision_threshold": "default SVC decision boundary (0)",
            "trained_on": "official train split only",
        },
        "grouped_cross_validation_train_plus_valid": {
            "folds": 5,
            "grouping": "class + numeric source image ID",
            "metrics": metrics(y[train_valid], cv_prediction),
        },
        "held_out_official_test": {
            "metrics": metrics(y[test], test_prediction),
            "warning": "Only 63 images; confidence intervals are wide and results are not clinical performance.",
        },
        "limitations": [
            "The dataset contains no child age or participant demographic metadata; pediatric performance cannot be inferred.",
            "Image classification results do not validate live webcam tracking or a clinical screening workflow.",
            "This candidate must not diagnose, rule out strabismus, or determine whether a child needs care.",
            "The test set is small and comes from the same dataset export; independent clinical validation is still required.",
        ],
    }

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "model": candidate,
        "feature": "OpenCV HOG, grayscale 96x96",
        "labels": list(MODEL_LABELS),
        "input": "one pre-cropped eye-pair image",
        "limitations": "Research candidate only; not pediatric-validated, not clinically validated, and not for webcam inference.",
    }, args.model_output)
    print(json.dumps(report["held_out_official_test"]["metrics"], indent=2))
    print(f"Saved report: {args.report}")
    print(f"Saved research-only model: {args.model_output}")


if __name__ == "__main__":
    main()
