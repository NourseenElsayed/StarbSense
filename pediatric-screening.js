// Parent/caregiver observations are contextual prompts, not a diagnostic score.
// Responses are held only in browser memory; this module never stores or transmits them.
export function assessPediatricObservations({
  ageBand = "unknown",
  eyeTurn = false,
  headTiltOrEyeClosure = false,
  poorTracking = false,
  familyHistory = false
} = {}) {
  const ageUnderThreeMonths = ageBand === "0-2";
  const ageAtLeastFourMonths = ["4-12", "13-36", "37-60", "61+"].includes(ageBand);
  const observedSigns = [];
  if (eyeTurn) observedSigns.push("observed_eye_turn");
  if (headTiltOrEyeClosure) observedSigns.push("head_posture_or_eye_closure");
  if (poorTracking && !ageUnderThreeMonths) observedSigns.push("tracking_concern");

  if (observedSigns.length) {
    return {
      level: "assessment",
      observedSigns,
      ageAtLeastFourMonths,
      messageKey: ageAtLeastFourMonths && eyeTurn ? "eye_turn_after_four_months" : "observed_signs"
    };
  }
  if (poorTracking && ageUnderThreeMonths) {
    return { level: "age_discussion", observedSigns: [], ageAtLeastFourMonths: false, messageKey: "tracking_under_three_months" };
  }
  if (familyHistory) {
    return { level: "risk_context", observedSigns: [], ageAtLeastFourMonths, messageKey: "family_history" };
  }
  return { level: "no_observation_reported", observedSigns: [], ageAtLeastFourMonths, messageKey: "no_observation" };
}
