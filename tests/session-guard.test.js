import test from "node:test";
import assert from "node:assert/strict";
import { createSessionGuard, getSessionQualityIssue } from "../session-guard.js";

const geometry = {
  face_detected: 1,
  face_width_norm: 0.4,
  face_center_x: 0.5,
  face_center_y: 0.5,
  head_yaw_proxy_deg: 0,
  head_pitch_proxy_deg: 0,
  head_roll_proxy_deg: 0
};
const landmarks = Array.from({ length: 478 }, () => ({ x: 0.5, y: 0.5 }));

test("quality guard identifies missing face, eyes, distance and head pose", () => {
  assert.equal(getSessionQualityIssue(null, geometry), "no_face");
  assert.equal(getSessionQualityIssue(landmarks.slice(0, 470), geometry), "eyes_not_clear");
  assert.equal(getSessionQualityIssue(landmarks, { ...geometry, face_width_norm: 0.1 }), "too_far");
  assert.equal(getSessionQualityIssue(landmarks, { ...geometry, head_yaw_proxy_deg: 25 }), "head_straight");
  assert.equal(getSessionQualityIssue(landmarks, geometry, "hidden"), "page_hidden");
  assert.equal(getSessionQualityIssue(landmarks, geometry, "visible", false), "camera_feed");
  assert.equal(getSessionQualityIssue(landmarks, geometry), null);
});

test("session guard pauses only after a sustained issue and resumes after stable frames", () => {
  const guard = createSessionGuard({ pauseAfterMs: 500, resumeAfterFrames: 3 });
  assert.equal(guard.update("no_face", 0), null);
  assert.equal(guard.update("no_face", 300), null);
  assert.deepEqual(guard.update("no_face", 500), { type: "pause", reason: "no_face" });
  assert.equal(guard.isPaused(), true);
  assert.equal(guard.update(null, 600), null);
  assert.equal(guard.update(null, 700), null);
  assert.deepEqual(guard.update(null, 800), { type: "resume" });
  assert.equal(guard.isPaused(), false);
});

test("brief quality loss resets before pause threshold", () => {
  const guard = createSessionGuard({ pauseAfterMs: 500 });
  guard.update("no_face", 0);
  assert.equal(guard.update(null, 300), null);
  assert.equal(guard.update("no_face", 400), null);
  assert.equal(guard.update("no_face", 700), null);
});
