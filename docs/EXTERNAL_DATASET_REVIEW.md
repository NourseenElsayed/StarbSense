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


## Binocular eye-movement reference dataset (2026)

- Paper and data/code repository: [Accurate AI-assisted binocular limbus eye tracking in participants performing visually guided eye-movement tasks](https://doi.org/10.3390/jemr19060139) and [Greenlee_etal_2026_data](https://github.com/mark-shovman/Greenlee_etal_2026_data).
- The repository README describes binocular limbus/gaze recordings, target/stimulus timing, fixation and vergence data, and participant-level metadata for 58 participants. Its repository contains an MIT license, but that alone does not clearly establish separate reuse terms for every data file.
- Import decision: **not imported into strabismus model training**. The dataset is an eye-movement measurement reference, not a clinician-labelled strabismus cohort; its participant metadata are not a pediatric clinical validation set. It may be useful for separate exploratory analysis of binocular tracking concepts only after confirming data reuse terms and checking task/camera compatibility.

## EyeInfo eye-tracking dataset

- Repository and paper: [fabricionarcizo/eyeinfo](https://github.com/fabricionarcizo/eyeinfo) and [High-Accuracy Gaze Estimation for Interpolation-Based Eye-Tracking Methods](https://doi.org/10.3390/vision5030041).
- The README describes 83 volunteers and annotated gaze targets, pupil centers, eye features, and corneal reflections. Raw data are retrieved through DVC from Google Drive. The repository has an MIT license for its software, but the dataset's separate reuse terms were not clearly established in the repository review.
- Import decision: **not imported**. The dataset is designed for gaze-estimation research and does not provide strabismus diagnosis labels or a pediatric clinical reference cohort.

## Additional Roboflow strabismus classification dataset

- Dataset: [eyes-pmves/strabismus](https://universe.roboflow.com/eyes-pmves/strabismus).
- The page lists CC BY 4.0, two classes (normal/crossed), and 92 images in its published version; 59 images are shown in the preview. The project description does not provide sufficient acquisition, participant, or clinical-label details.
- Import decision: **not merged into training**. Its small size and limited provenance/participant metadata prevent a reliable independent evaluation, and overlap with existing public image sources cannot be ruled out.

## Updated acquisition decision

The additional resources found in this review do not provide a clearly licensed, sufficiently documented, participant-independent, pediatric strabismus image cohort suitable for adding to the current classifier. They are retained as literature or exploratory measurement references only. The existing 1,525-image Roboflow binary experiment remains separate and offline; no new dataset was mixed into its training or test split.
