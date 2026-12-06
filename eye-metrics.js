// Experimental iris position relative to the eye corners.
// MediaPipe coordinates describe the unmirrored camera frame, while the
// on-screen selfie preview is mirrored horizontally. Convert X to preview
// orientation so both eyes use the same left/right sign convention.
const finite = value => {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};

export function calculateRelativeIris(landmarks, outerIndex, innerIndex, irisIndex) {
  const outer = landmarks?.[outerIndex];
  const inner = landmarks?.[innerIndex];
  const iris = landmarks?.[irisIndex];
  if (!outer || !inner || !iris) {
    return { horizontal: null, vertical: null, eyeWidth: null, axisAngleDeg: null };
  }

  const ox = finite(outer.x), oy = finite(outer.y);
  const ix = finite(inner.x), iy = finite(inner.y);
  const px = finite(iris.x), py = finite(iris.y);
  if ([ox, oy, ix, iy, px, py].some(value => value === null)) {
    return { horizontal: null, vertical: null, eyeWidth: null, axisAngleDeg: null };
  }

  const dx = ix - ox;
  const dy = iy - oy;
  const eyeWidth = Math.hypot(dx, dy);
  if (!Number.isFinite(eyeWidth) || eyeWidth < 0.005) {
    return { horizontal: null, vertical: null, eyeWidth: null, axisAngleDeg: null };
  }

  const centerX = (ox + ix) / 2;
  const centerY = (oy + iy) / 2;

  return {
    // Positive = toward the right side of the mirrored on-screen preview.
    // Raw camera X increases in the opposite direction because the preview
    // uses CSS scaleX(-1).
    horizontal: (centerX - px) / eyeWidth,
    // Positive = down in the image/preview.
    vertical: (py - centerY) / eyeWidth,
    eyeWidth,
    axisAngleDeg: Math.atan2(dy, dx) * 180 / Math.PI
  };
}
