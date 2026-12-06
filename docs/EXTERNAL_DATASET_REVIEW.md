# External dataset review for StarbSense

Review date: 6 December 2026

This file records potentially relevant public resources and why they are or are not imported. Public availability alone is not enough: a dataset also needs clear provenance, suitable labels, a usable license or data-use agreement, and a split that prevents participant-level leakage.

## Strabismus-related eye-tracking paper

- Paper: [AI-Assisted Strabismus Diagnosis Using Eye-Tracking and Machine Learning](https://doi.org/10.3390/diagnostics16060910)
- Linked repository: [hyunwoongko/strabismus-recognition](https://github.com/hyunwoongko/strabismus-recognition)
- The paper states that anonymized coordinate-based eye-tracking data and source code are publicly available and that original patient videos / identifiable personal information are not included.
- Import decision: **not imported into model training yet**. The linked repository currently has no declared GitHub license, its README describes an older Korean-language local application, and the visible repository structure does not provide a clear, versioned data dictionary or terms for reusing the data. The repository metadata also shows an old last-push date. These discrepancies need author clarification before redistribution or model training.
- Potential research use after verification: compare coordinate-based feature engineering and task-specific gaze analysis. Do not treat the paper's reported performance as StarbSense performance.

## Smooth-pursuit benchmark

- Paper: [Eye movement benchmark data for smooth-pursuit classification](https://www.nature.com/articles/s41597-026-06963-4)
- The resource includes eye-movement recordings and target trajectories and is relevant to studying pursuit versus fixation.
- Import decision: **not imported**. It is a movement-event benchmark, not a strabismus-labelled clinical dataset. Its access and reuse terms should be checked at the original repository before any download or redistribution.
- Potential research use after permission review: evaluate general movement-event processing, not strabismus classification.

## Mendeley Strabismus Detection Module

- Dataset page: [Strabismus Detection Module](https://data.mendeley.com/datasets/4cbdg64773/1)
- The dataset description reports 27 images (26 strabismus and 1 normal) from a proprietary image collection.
- Import decision: **not imported**. The extreme class imbalance and limited sample count make it unsuitable as a reliable training or validation source for this project.

## Current project rule

Do not merge any of these resources into the existing training set until the dataset license / data-use terms, label definitions, participant independence, and permitted use are verified. Keep the current static-image models separate from live webcam tracking. A live-session quality pause is a data-acquisition safeguard, not a clinical judgment.
