// Conservative session-quality guard for the experimental visual-following task.
// It pauses only when camera/face/eye tracking quality is unavailable; it does not
// infer a diagnosis or decide whether a participant is intentionally fixating.
const finite = value => Number.isFinite(Number(value)) ? Number(value) : null;

function validPoint(point) {
  return finite(point?.x) !== null && finite(point?.y) !== null;
}

export function getSessionQualityIssue(landmarks, geometry, visibilityState = "visible", videoReady = true) {
  if (visibilityState !== "visible") return "page_hidden";
  if (!videoReady) return "camera_feed";
  if (!Array.isArray(landmarks) || landmarks.length === 0) return "no_face";
  if (landmarks.length < 478 || !validPoint(landmarks[468]) || !validPoint(landmarks[473])) {
    return "eyes_not_clear";
  }
  if (!geometry || geometry.face_detected !== 1) return "no_face";

  const width = finite(geometry.face_width_norm);
  const centerX = finite(geometry.face_center_x);
  const centerY = finite(geometry.face_center_y);
  if (width === null || centerX === null || centerY === null) return "no_face";
  if (width < 0.24) return "too_far";
  if (width > 0.78) return "too_close";
  if (centerX < 0.32 || centerX > 0.68 || centerY < 0.22 || centerY > 0.78) return "center_face";

  const yaw = finite(geometry.head_yaw_proxy_deg);
  const pitch = finite(geometry.head_pitch_proxy_deg);
  const roll = finite(geometry.head_roll_proxy_deg);
  if ((yaw !== null && Math.abs(yaw) > 20) ||
      (pitch !== null && Math.abs(pitch) > 20) ||
      (roll !== null && Math.abs(roll) > 15)) return "head_straight";

  return null;
}

export function createSessionGuard({ pauseAfterMs = 750, resumeAfterFrames = 8 } = {}) {
  let paused = false;
  let issueSince = null;
  let activeIssue = null;
  let clearFrames = 0;

  return {
    update(issue, now) {
      if (issue) {
        clearFrames = 0;
        if (!paused) {
          if (activeIssue !== issue) {
            activeIssue = issue;
            issueSince = now;
          }
          if (issueSince !== null && now - issueSince >= pauseAfterMs) {
            paused = true;
            return { type: "pause", reason: issue };
          }
        }
        return null;
      }

      activeIssue = null;
      issueSince = null;
      if (!paused) return null;
      clearFrames += 1;
      if (clearFrames >= resumeAfterFrames) {
        paused = false;
        clearFrames = 0;
        return { type: "resume" };
      }
      return null;
    },
    forcePause(reason) {
      if (paused) return null;
      paused = true;
      activeIssue = reason;
      issueSince = null;
      clearFrames = 0;
      return { type: "pause", reason };
    },
    reset() {
      paused = false;
      issueSince = null;
      activeIssue = null;
      clearFrames = 0;
    },
    isPaused() {
      return paused;
    }
  };
}
