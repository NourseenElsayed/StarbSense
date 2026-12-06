import test from "node:test";
import assert from "node:assert/strict";
import { calculateRelativeIris } from "../eye-metrics.js";

function landmarks() {
  return Array.from({ length: 478 }, () => ({ x: 0.5, y: 0.5 }));
}

test("both eyes report the same horizontal sign for the same camera-space movement", () => {
  const points = landmarks();
  // Subject-right eye: outer 33, inner 133, iris 468.
  points[33] = { x: 0.35, y: 0.50 };
  points[133] = { x: 0.42, y: 0.50 };
  points[468] = { x: 0.395, y: 0.50 };
  // Subject-left eye: outer 263, inner 362, iris 473.
  points[263] = { x: 0.65, y: 0.50 };
  points[362] = { x: 0.58, y: 0.50 };
  points[473] = { x: 0.625, y: 0.50 };

  const right = calculateRelativeIris(points, 33, 133, 468);
  const left = calculateRelativeIris(points, 263, 362, 473);
  assert.ok(right.horizontal < 0);
  assert.ok(left.horizontal < 0);
  assert.ok(Math.abs(right.horizontal - left.horizontal) < 1e-9);
});

test("vertical displacement uses the same sign convention for both eyes", () => {
  const points = landmarks();
  points[33] = { x: 0.35, y: 0.50 };
  points[133] = { x: 0.42, y: 0.50 };
  points[468] = { x: 0.385, y: 0.51 };
  points[263] = { x: 0.65, y: 0.50 };
  points[362] = { x: 0.58, y: 0.50 };
  points[473] = { x: 0.615, y: 0.51 };

  const right = calculateRelativeIris(points, 33, 133, 468);
  const left = calculateRelativeIris(points, 263, 362, 473);
  assert.ok(right.vertical > 0);
  assert.ok(left.vertical > 0);
  assert.ok(Math.abs(right.vertical - left.vertical) < 1e-9);
});

test("missing or degenerate landmarks return null metrics", () => {
  const points = landmarks();
  points[33] = { x: 0.4, y: 0.5 };
  points[133] = { x: 0.4, y: 0.5 };
  points[468] = { x: 0.4, y: 0.5 };
  const result = calculateRelativeIris(points, 33, 133, 468);
  assert.equal(result.horizontal, null);
  assert.equal(result.vertical, null);
  assert.equal(result.eyeWidth, null);
});
