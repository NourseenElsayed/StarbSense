import test from "node:test";
import assert from "node:assert/strict";
import { assessPediatricObservations } from "../pediatric-screening.js";

test("observed eye turn after four months prompts professional assessment", () => {
  const result = assessPediatricObservations({ ageBand: "4-12", eyeTurn: true });
  assert.equal(result.level, "assessment");
  assert.equal(result.messageKey, "eye_turn_after_four_months");
});
test("head tilt or closing one eye prompts follow-up", () => {
  assert.equal(assessPediatricObservations({ ageBand: "13-36", headTiltOrEyeClosure: true }).level, "assessment");
});
test("poor tracking after three months prompts assessment", () => {
  assert.equal(assessPediatricObservations({ ageBand: "3-4", poorTracking: true }).level, "assessment");
});
test("tracking concern under three months is framed age-appropriately", () => {
  assert.equal(assessPediatricObservations({ ageBand: "0-2", poorTracking: true }).level, "age_discussion");
});
test("family history alone is risk context, not a positive screen", () => {
  assert.equal(assessPediatricObservations({ ageBand: "37-60", familyHistory: true }).level, "risk_context");
});
test("no reported observation is not described as a normal eye result", () => {
  assert.equal(assessPediatricObservations({ ageBand: "61+" }).level, "no_observation_reported");
});
