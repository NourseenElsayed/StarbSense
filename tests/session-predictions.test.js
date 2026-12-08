import test from "node:test";
import assert from "node:assert/strict";
import { aggregateSessionPredictions } from "../session-predictions.js";
const frames = (labels, task = "binary") => labels.map(predicted_label => ({ [task]: { predicted_label } }));

test("requires adequate frame coverage", () => {
  const result = aggregateSessionPredictions(frames(["strabismus","strabismus","strabismus","strabismus"]), "binary", 17);
  assert.equal(result.predicted_label, "inconclusive");
  assert.equal(result.evaluated_frames, 4);
});
test("requires at least 60 percent vote agreement", () => {
  const result = aggregateSessionPredictions(frames(["strabismus","strabismus","strabismus","strabismus-free","strabismus-free","strabismus-free","strabismus"]), "binary", 7);
  assert.equal(result.predicted_label, "inconclusive");
  assert.equal(result.consensus_ratio, 0.571);
});
test("accepts adequate coverage and strong unique agreement", () => {
  const result = aggregateSessionPredictions(frames(["strabismus","strabismus","strabismus","strabismus","strabismus","strabismus-free","strabismus","strabismus"]), "binary", 10);
  assert.equal(result.predicted_label, "strabismus");
  assert.equal(result.evaluated_frames, 8);
  assert.equal(result.consensus_ratio, 0.875);
});
test("keeps explicitly skipped results inconclusive", () => {
  const result = aggregateSessionPredictions([{ binary: { model_evaluation_skipped: true, reason: "not validated" } }], "binary", 17);
  assert.equal(result.predicted_label, "inconclusive");
  assert.equal(result.model_evaluation_skipped, true);
});

test("averages decision scores across frames instead of following the majority label", () => {
  const results = [
    { binary: { predicted_label: "strabismus-free", decision_scores: { strabismus: -0.1, strabismus_free: 0.1 } } },
    { binary: { predicted_label: "strabismus-free", decision_scores: { strabismus: -0.1, strabismus_free: 0.1 } } },
    { binary: { predicted_label: "strabismus-free", decision_scores: { strabismus: -0.1, strabismus_free: 0.1 } } },
    { binary: { predicted_label: "strabismus", decision_scores: { strabismus: 10, strabismus_free: -10 } } },
    { binary: { predicted_label: "strabismus", decision_scores: { strabismus: 10, strabismus_free: -10 } } }
  ];
  const result = aggregateSessionPredictions(results, "binary", 5);
  assert.equal(result.predicted_label, "strabismus");
  assert.equal(result.evaluated_frames, 5);
  assert.equal(result.average_decision_scores.strabismus, 3.94);
  assert.equal(result.average_decision_scores.strabismus_free, -3.94);
});
