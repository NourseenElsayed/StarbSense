# StarbSense video-sequence training

## What this trains

This is the first offline research baseline for the **video movement pathway**. It consumes one CSV export per recording, where every row is a timestamped frame and contains the iris-relative coordinates already extracted by StarbSense/MediaPipe. It derives per-task temporal summaries (position, movement speed, binocular position difference, head-motion proxies, target location and data coverage), then trains a Random Forest over complete recordings.

It does **not** train on independent still images, and it does not yet learn directly from raw video pixels. It is a transparent first baseline for checking whether temporal features contain reproducible signal before considering a GRU/LSTM/temporal CNN.

## Software

The existing `requirements.txt` already contains the required stack: NumPy, pandas, scikit-learn, OpenCV and joblib. No large deep-learning framework or pretrained strabismus model is needed for this first baseline.

On Windows, from the repository root:

```powershell
python -m pip install -r requirements.txt
```

## Data required

A qualified supervisor must approve the dataset and its intended use. For recordings involving minors, obtain the required institutional/school approvals, parent/guardian permission and participant assent. Keep raw video and participant-level health data private and local. Do not commit them to GitHub.

For each approved recording, export the StarbSense frame-sample CSV and place it under `data/raw/`. Add one row to `data/manifests/dataset_manifest.csv` using the existing template. For this trainer:
- `modality` must be `video_features_csv` (or `video_session_csv`);
- `relative_path` points to that recording's frame CSV relative to `data/raw/`;
- `participant_id` is a pseudonymous ID, not a name;
- `label` is the exact category provided by the qualified reference assessment;
- `label_source` and `reference_test` must be documented;
- `consent_and_use_status` must be `approved`;
- `license` must record the permission/license basis.

Do not label recordings from the StarbSense output itself. Do not turn generic gaze-target labels into strabismus labels.

## Participant-separated split and training

```powershell
python tools/dataset_tools.py audit
python tools/dataset_tools.py split --seed 42
python tools/train_video_sequence.py
```

The trainer reads `data/splits/participants.csv`; all recordings from one participant stay in the same train, validation or test partition. It trains only on the training participants and reports validation and held-out test metrics separately. Review class balance and participant counts before interpreting any result.

Outputs are local-only:
- `models/video_sequence_rf.joblib`
- `data/reports/video_sequence_baseline.json`

## Next model after the baseline

Only after there are enough approved, diverse recordings and a stable participant-level baseline should the project compare a GRU/LSTM or temporal convolutional network using fixed-length sequences. A larger neural network cannot compensate for missing or unreliable labels.

## Limits

This is an exploratory engineering baseline, not a medical device or validated screening tool. Its normalized iris coordinates are not calibrated gaze angles or direct measurements of ocular alignment. A successful training run is not evidence of clinical validity.
