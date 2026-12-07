/**
 * Build a square crop around both eyes while preserving the camera image's
 * aspect ratio. The downstream HOG pipeline resizes to 96x96, so this keeps
 * the webcam crop geometry consistent with square training images.
 */
export function getSquareEyeCropRect(frameWidth, frameHeight, xs, ys) {
  if (
    !Number.isFinite(frameWidth) ||
    !Number.isFinite(frameHeight) ||
    frameWidth < 32 ||
    frameHeight < 32 ||
    !Array.isArray(xs) ||
    !Array.isArray(ys) ||
    xs.length < 2 ||
    ys.length < 2 ||
    !xs.every(Number.isFinite) ||
    !ys.every(Number.isFinite)
  ) {
    return null;
  }

  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const eyeSpan = maxX - minX;
  if (!Number.isFinite(eyeSpan) || eyeSpan < frameWidth * 0.08) return null;

  const paddedWidth = eyeSpan * 1.2;
  const paddedHeight = (maxY - minY) + eyeSpan * 0.44;
  const size = Math.ceil(Math.max(paddedWidth, paddedHeight, 32));
  if (size > frameWidth || size > frameHeight) return null;

  const centerX = (minX + maxX) / 2;
  const centerY = (minY + maxY) / 2;
  const x = Math.round(Math.min(frameWidth - size, Math.max(0, centerX - size / 2)));
  const y = Math.round(Math.min(frameHeight - size, Math.max(0, centerY - size / 2)));

  return { x, y, size };
}


/**
 * Capture after the participant has had time to follow the current target.
 * The first frame immediately after a target change is often a transition,
 * not a representative fixation frame.
 */
export function shouldCaptureEyeCrop(taskElapsedMs, taskDurationMs) {
  if (!Number.isFinite(taskElapsedMs) || !Number.isFinite(taskDurationMs) || taskElapsedMs < 0 || taskDurationMs <= 0) {
    return false;
  }
  // Divide after multiplying to avoid floating-point threshold drift (e.g. 55% of 1400 ms).
  const captureAfterMs = Math.min(800, Math.max(350, (taskDurationMs * 55) / 100));
  return taskElapsedMs >= captureAfterMs;
}
