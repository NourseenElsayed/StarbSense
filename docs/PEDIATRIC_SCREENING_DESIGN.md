# Pediatric early-screening design notes

## Intended role

StarbSense remains an experimental research prototype. The pediatric additions organize caregiver observations and summarize camera-derived measurements; they do not diagnose strabismus, rule it out, or replace a comprehensive pediatric eye examination.

## Clinical concepts informing the design

- The joint AAO/AAPOS policy recommends age-appropriate childhood vision screening. For infants and toddlers, routine assessment includes external inspection, pupil examination, corneal light reflection, and fixation/following behavior.
- AAPOS guidance recommends referral when an infant is not tracking well after 3 months of age.
- The AAP clinical report describes the corneal light-reflex (Hirschberg) test and cover test as clinical methods for assessing alignment. The cover test requires the child to fixate on an appropriate target while an examiner alternately covers the eyes. StarbSense does not perform either clinical test.
- The AAP clinical report states that persistent horizontal strabismus after 4 months of age should be referred for evaluation.
- Caregiver observations such as an eye appearing to turn, head tilt, or closing one eye can be useful history. Intermittent misalignment may not appear during one short camera session, so a reassuring-looking session cannot exclude it.
- Family history of strabismus or amblyopia is contextual risk information, not a diagnosis.

## What was added

1. An optional caregiver observation checklist with age bands, intermittent eye-turn observations, head posture / eye closure, fixation-following concerns, and family history.
2. Guidance is phrased as follow-up context, not a risk percentage or positive/negative diagnosis.
3. The checklist remains in browser memory only. It is not added to CSV exports or sent to the API.
4. A descriptive binocular target-response difference is calculated from the two eyes' normalized iris positions relative to the center tasks. It has no clinical threshold and must not be interpreted as an alignment measurement.

## Why the live model is not enabled

The available 1,525-image Roboflow dataset is labeled for binary image classification but contains no child age metadata or clinical reference information for StarbSense webcam sessions. Its reported image-level metrics cannot establish pediatric screening sensitivity or specificity. The separate five-class archive has no documented participant/source IDs or sufficiently verified provenance for clinical use.

The new binary model candidate is therefore kept as an offline research experiment. It is not wired into live webcam inference.

## Validation required before stronger claims

- Obtain appropriately approved, consented pediatric data with clinician-confirmed reference assessments and clear inclusion criteria.
- Record intermittent cases and relevant examination context; a single image cannot represent all intermittent presentations.
- Split data by participant, not by frame or image variant.
- Compare outputs against masked pediatric ophthalmologist / orthoptist assessments.
- Report sensitivity, specificity, confidence intervals, false negatives, false positives, and subgroup performance.
- Evaluate on an independent site and ordinary webcam hardware before making real-world performance claims.

## References

- American Academy of Ophthalmology and American Association for Pediatric Ophthalmology and Strabismus. *Vision Screening for Infants and Children* (2022): https://www.aao.org/education/clinical-statement/vision-screening-infants-children-2022
- American Association for Pediatric Ophthalmology and Strabismus. *Vision Screening Recommendations*: https://engage.aapos.org/syndicated/vision-screening
- American Academy of Pediatrics. *Procedures for the Evaluation of the Visual System by Pediatricians* (2016; reaffirmed 2022): https://publications.aap.org/pediatrics/article/137/1/e20153597/52806/Procedures-for-the-Evaluation-of-the-Visual-System
- American Academy of Ophthalmology. *Strabismus in Children* (2026): https://www.aao.org/salud-ocular/consejos/strabismus-in-children
