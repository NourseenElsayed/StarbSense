import test from "node:test";
import assert from "node:assert/strict";
import { summarizeBinocularResponse } from "../eye-metrics.js";

const protocol = [
  { label: "Center", phase: "center" },
  { label: "Left", phase: "left" },
  { label: "Return", phase: "center-return" },
  { label: "Right", phase: "right" },
  { label: "Final center", phase: "center" }
];
const sample = (task_index, leftH, rightH, leftV = 0, rightV = 0) => ({
  task_index,
  left_iris_horizontal_relative: leftH,
  right_iris_horizontal_relative: rightH,
  left_iris_vertical_relative: leftV,
  right_iris_vertical_relative: rightV
});

test("equal binocular responses produce zero descriptive difference", () => {
  const data = [
    sample(1, 0, 0), sample(1, 0, 0), sample(5, 0, 0),
    sample(2, -0.2, -0.2), sample(2, -0.18, -0.18),
    sample(4, 0.2, 0.2), sample(4, 0.18, 0.18)
  ];
  const result = summarizeBinocularResponse(data, protocol);
  assert.equal(result.pairedTaskCount, 2);
  assert.ok(result.meanHorizontalDifference < 1e-9);
  assert.ok(result.meanVerticalDifference < 1e-9);
});

test("unequal per-eye movement is quantified without assigning a diagnosis", () => {
  const data = [
    sample(1, 0, 0), sample(5, 0, 0),
    sample(2, -0.2, -0.05), sample(2, -0.2, -0.05),
    sample(4, 0.2, 0.05), sample(4, 0.2, 0.05)
  ];
  const result = summarizeBinocularResponse(data, protocol);
  assert.equal(result.pairedTaskCount, 2);
  assert.ok(Math.abs(result.meanHorizontalDifference - 0.15) < 1e-9);
});

test("missing baseline or paired eye data returns no metric", () => {
  assert.equal(summarizeBinocularResponse([sample(2, 1, 1)], protocol), null);
});
