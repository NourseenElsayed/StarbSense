#!/usr/bin/env python3
"""Train an offline research baseline from frame-by-frame StarbSense video features.

Each manifest row represents one recording's exported frame-sample CSV. The
classifier sees temporal summaries of iris motion, binocular position, target
position and head-motion proxies. It never treats frames as independent people.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = (ROOT / "data" / "raw").resolve()
MANIFEST = ROOT / "data" / "manifests" / "dataset_manifest.csv"
PARTICIPANT_SPLITS = ROOT / "data" / "splits" / "participants.csv"
REPORT_PATH = ROOT / "data" / "reports" / "video_sequence_baseline.json"
MODEL_PATH = ROOT / "models" / "video_sequence_rf.joblib"

REQUIRED_MANIFEST_COLUMNS = {
    "sample_id", "participant_id", "relative_path", "source_id",
    "source_version", "modality", "label", "label_source",
    "reference_test", "consent_and_use_status", "license",
}
IRIS_COLUMNS = [
    "left_iris_horizontal_relative", "left_iris_vertical_relative",
    "right_iris_horizontal_relative", "right_iris_vertical_relative",
]
HEAD_COLUMNS = [
    "head_rotation_x_proxy_deg", "head_rotation_y_proxy_deg",
    "head_rotation_z_proxy_deg",
]
TASK_COUNT = 17


def _numeric(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype=float)
    return pd.to_numeric(frame[column], errors="coerce")


def _stats(values: pd.Series | np.ndarray, prefix: str) -> dict[str, float]:
    series = pd.to_numeric(pd.Series(values), errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    ).dropna()
    if series.empty:
        return {f"{prefix}_{name}": np.nan for name in
                ("mean", "std", "median", "p95", "min", "max", "range")}
    return {
        f"{prefix}_mean": float(series.mean()),
        f"{prefix}_std": float(series.std()) if len(series) > 1 else np.nan,
        f"{prefix}_median": float(series.median()),
        f"{prefix}_p95": float(series.quantile(0.95)),
        f"{prefix}_min": float(series.min()),
        f"{prefix}_max": float(series.max()),
        f"{prefix}_range": float(series.max() - series.min()),
    }


def extract_recording_features(frame_csv: Path) -> dict[str, float]:
    """Convert one recording's timestamped frame rows into a fixed feature vector."""
    frame = pd.read_csv(frame_csv)
    required = {"elapsed_ms", "task_index", *IRIS_COLUMNS}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"{frame_csv.name} is missing columns: {', '.join(missing)}")

    frame["elapsed_ms"] = _numeric(frame, "elapsed_ms")
    frame["task_index"] = _numeric(frame, "task_index")
    frame = frame.dropna(subset=["elapsed_ms", "task_index"]).sort_values(
        ["task_index", "elapsed_ms"], kind="stable"
    )
    if frame.empty:
        raise ValueError(f"{frame_csv.name} has no valid timestamped frames.")

    for column in IRIS_COLUMNS + HEAD_COLUMNS + ["target_x_percent", "target_y_percent"]:
        frame[column] = _numeric(frame, column)

    left_h, left_v = frame[IRIS_COLUMNS[0]], frame[IRIS_COLUMNS[1]]
    right_h, right_v = frame[IRIS_COLUMNS[2]], frame[IRIS_COLUMNS[3]]
    paired = left_h.notna() & left_v.notna() & right_h.notna() & right_v.notna()
    if int(paired.sum()) < 10:
        raise ValueError(
            f"{frame_csv.name} has only {int(paired.sum())} paired valid iris frames; "
            "at least 10 are required for a temporal sample."
        )

    frame["binocular_dx"] = left_h - right_h
    frame["binocular_dy"] = left_v - right_v
    frame["binocular_distance"] = np.hypot(
        frame["binocular_dx"], frame["binocular_dy"]
    )

    for eye, h_col, v_col in (
        ("left", IRIS_COLUMNS[0], IRIS_COLUMNS[1]),
        ("right", IRIS_COLUMNS[2], IRIS_COLUMNS[3]),
    ):
        dt = frame.groupby("task_index")["elapsed_ms"].diff() / 1000.0
        dh = frame.groupby("task_index")[h_col].diff()
        dv = frame.groupby("task_index")[v_col].diff()
        valid_dt = dt.gt(0) & dt.le(1.0)
        frame[f"{eye}_speed"] = np.hypot(dh, dv) / dt.where(valid_dt)

    result: dict[str, float] = {
        "recording_frame_count": float(len(frame)),
        "paired_iris_frame_count": float(paired.sum()),
        "paired_iris_frame_rate": float(paired.mean()),
        "task_coverage": float(frame["task_index"].nunique() / TASK_COUNT),
    }

    signal_columns = (
        IRIS_COLUMNS + ["binocular_dx", "binocular_dy", "binocular_distance",
                        "left_speed", "right_speed"] + HEAD_COLUMNS +
        ["target_x_percent", "target_y_percent"]
    )
    for task_index in range(1, TASK_COUNT + 1):
        group = frame.loc[frame["task_index"] == task_index]
        result[f"task_{task_index}_frame_count"] = float(len(group))
        for column in signal_columns:
            result.update(_stats(
                group[column] if column in group else pd.Series(dtype=float),
                f"task_{task_index}_{column}",
            ))
    return result


def load_splits(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Participant split file not found: {path}. "
            "Run: python tools/dataset_tools.py split --seed 42"
        )
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    mapping: dict[str, str] = {}
    for row in rows:
        participant = (row.get("participant_id") or "").strip()
        split = (row.get("split") or "").strip().lower()
        if not participant or split not in {"train", "validation", "test"}:
            raise ValueError("participants.csv contains an empty ID or invalid split.")
        if participant in mapping:
            raise ValueError(f"Participant {participant} appears more than once in split file.")
        mapping[participant] = split
    return mapping


def load_recordings(manifest_path: Path, split_path: Path):
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Manifest not found: {manifest_path}. Copy the template and fill it "
            "only with approved, pseudonymous recording metadata."
        )
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED_MANIFEST_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError("Manifest is missing columns: " + ", ".join(sorted(missing)))
        rows = list(reader)

    splits = load_splits(split_path)
    samples, labels, participants, sample_ids = [], [], [], []
    seen_ids = set()
    for row in rows:
        if row.get("modality", "").strip().lower() not in {
            "video_features_csv", "video_session_csv"
        }:
            continue
        sample_id = row.get("sample_id", "").strip()
        participant = row.get("participant_id", "").strip()
        label = row.get("label", "").strip()
        relative = row.get("relative_path", "").strip()
        if not sample_id or sample_id in seen_ids:
            raise ValueError(f"Missing or duplicate sample_id: {sample_id!r}")
        seen_ids.add(sample_id)
        if not label:
            raise ValueError(f"{sample_id}: the reference label is empty.")
        if not row.get("source_id", "").strip() or not row.get("source_version", "").strip():
            raise ValueError(f"{sample_id}: source ID and version must be documented.")
        if row.get("consent_and_use_status", "").strip().lower() != "approved":
            raise ValueError(f"{sample_id}: consent/use status is not approved.")
        if not row.get("license", "").strip():
            raise ValueError(f"{sample_id}: license/permission record is missing.")
        if not row.get("label_source", "").strip() or row["label_source"].strip().lower() == "unknown":
            raise ValueError(f"{sample_id}: label source must be documented.")
        if not row.get("reference_test", "").strip() or row["reference_test"].strip().lower() in {"unknown", "not reported"}:
            raise ValueError(f"{sample_id}: reference test must be documented.")
        if not participant or participant not in splits:
            raise ValueError(f"{sample_id}: participant is missing from participant split file.")
        path = (DATA_ROOT / relative).resolve()
        try:
            path.relative_to(DATA_ROOT)
        except ValueError as error:
            raise ValueError(f"{sample_id}: path escapes data/raw.") from error
        if not path.is_file() or path.suffix.lower() != ".csv":
            raise ValueError(f"{sample_id}: expected a frame-feature CSV under data/raw.")
        features = extract_recording_features(path)
        samples.append(features)
        labels.append(label)
        participants.append(participant)
        sample_ids.append(sample_id)

    if not samples:
        raise ValueError(
            "No approved video_features_csv or video_session_csv entries were found."
        )
    return pd.DataFrame(samples).replace([np.inf, -np.inf], np.nan), np.asarray(labels), np.asarray(participants), sample_ids, splits


def evaluate(model, X, y, mask, split_name):
    if not mask.any():
        return {"status": "not_available", "reason": f"No {split_name} recordings."}
    predicted = model.predict(X.loc[mask])
    labels = sorted(set(y) | set(predicted))
    return {
        "recordings": int(mask.sum()),
        "participants": int(len(set(model._starbsense_participants[mask]))),
        "accuracy": float(accuracy_score(y[mask], predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y[mask], predicted)),
        "confusion_matrix_label_order": labels,
        "confusion_matrix": confusion_matrix(y[mask], predicted, labels=labels).tolist(),
        "classification_report": classification_report(
            y[mask], predicted, labels=labels, output_dict=True, zero_division=0
        ),
        "note": "Exploratory participant-separated research metrics; not clinical performance.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--splits", type=Path, default=PARTICIPANT_SPLITS)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    parser.add_argument("--model-output", type=Path, default=MODEL_PATH)
    args = parser.parse_args()

    X, y, participants, sample_ids, split_map = load_recordings(args.manifest, args.splits)
    split = np.asarray([split_map[p] for p in participants])
    train, validation, test = split == "train", split == "validation", split == "test"
    if len(set(participants[train])) < 2 or len(set(y[train])) < 2:
        raise ValueError("Training needs at least 2 training participants and 2 training labels.")
    if not validation.any() or not test.any():
        raise ValueError("Separate validation and test recordings are both required.")
    if len(set(participants[test])) < 1:
        raise ValueError("The held-out test split needs at least one participant.")

    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
        ("classifier", RandomForestClassifier(
            n_estimators=400, min_samples_leaf=2, class_weight="balanced_subsample",
            random_state=42, n_jobs=-1,
        )),
    ])
    model.fit(X.loc[train], y[train])
    model._starbsense_participants = participants
    results = {
        "status": "offline_video_sequence_research_baseline",
        "input": "One CSV per recording, with one row per timestamped frame from StarbSense video tracking.",
        "features": "Per-task temporal summaries of relative iris positions, binocular differences, iris speed, head-motion proxies, target coordinates and frame/quality coverage.",
        "model": "Median imputation plus RandomForest; exploratory baseline, not a clinical model.",
        "split": {
            name: {
                "recordings": int((split == name).sum()),
                "participants": int(len(set(participants[split == name]))),
                "labels": pd.Series(y[split == name]).value_counts().to_dict(),
            }
            for name in ("train", "validation", "test")
        },
        "validation": evaluate(model, X, y, validation, "validation"),
        "held_out_test": evaluate(model, X, y, test, "test"),
        "sample_ids": sample_ids,
        "limitations": [
            "The model learns from temporal landmark features extracted from video, not raw video pixels.",
            "Labels must come from an explicitly documented, qualified reference assessment; labels are not inferred from eye movement.",
            "All recordings from a participant remain in one split to reduce identity leakage.",
            "Small or unrepresentative cohorts cannot establish generalization or clinical performance.",
            "This model must not diagnose, screen for, or rule out strabismus.",
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "pipeline": model,
        "feature_columns": list(X.columns),
        "labels": sorted(set(y)),
        "input": results["input"],
        "limitations": results["limitations"],
    }, args.model_output)
    print(json.dumps({
        "status": results["status"],
        "split": results["split"],
        "validation": results["validation"],
        "held_out_test": results["held_out_test"],
        "report": str(args.report),
        "model": str(args.model_output),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
