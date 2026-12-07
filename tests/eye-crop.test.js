import test from "node:test";
import assert from "node:assert/strict";
import { getSquareEyeCropRect } from "../eye-crop.js";

test("eye-pair crop is square and includes padding around both eyes", () => {
  const rect = getSquareEyeCropRect(
    1280,
    720,
    [420, 860, 435, 845],
    [300, 310, 340, 345]
  );
  assert.ok(rect);
  assert.equal(rect.size, rect.size);
  assert.ok(rect.size >= 440 * 1.2);
  assert.ok(rect.x >= 0 && rect.y >= 0);
  assert.ok(rect.x + rect.size <= 1280);
  assert.ok(rect.y + rect.size <= 720);
});

test("square crop shifts inside frame bounds near an edge", () => {
  const rect = getSquareEyeCropRect(640, 480, [15, 180], [120, 160]);
  assert.ok(rect);
  assert.equal(rect.x, 0);
  assert.ok(rect.y >= 0);
  assert.ok(rect.x + rect.size <= 640);
  assert.ok(rect.y + rect.size <= 480);
});

test("invalid, tiny, or oversized eye regions are rejected", () => {
  assert.equal(getSquareEyeCropRect(640, 480, [10], [20]), null);
  assert.equal(getSquareEyeCropRect(640, 480, [100, 120], [100, 110]), null);
  assert.equal(getSquareEyeCropRect(640, 480, [100, 600], [100, 110]), null);
});


test("waits until the participant has had time to follow the target", async () => {
  const { shouldCaptureEyeCrop } = await import("../eye-crop.js");
  assert.equal(shouldCaptureEyeCrop(0, 1400), false);
  assert.equal(shouldCaptureEyeCrop(500, 1400), false);
  assert.equal(shouldCaptureEyeCrop(770, 1400), true);
  assert.equal(shouldCaptureEyeCrop(550, 1000), true);
  assert.equal(shouldCaptureEyeCrop(200, 1000), false);
  assert.equal(shouldCaptureEyeCrop(Number.NaN, 1000), false);
});
