// Experimental iris position relative to the eye corners and shared face axis.
// Coordinates are measured in the unmirrored camera frame. The common face
// axis keeps both eyes on one coordinate system and compensates for head roll.
const finite = value => {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};

export function calculateFaceAxis(landmarks) {
  const point = index => {
    const p = landmarks?.[index];
    const x = finite(p?.x), y = finite(p?.y);
    return x === null || y === null ? null : { x, y };
  };
  const rightOuter = point(33);
  const rightInner = point(133);
  const leftOuter = point(263);
  const leftInner = point(362);
  if (!rightOuter || !rightInner || !leftOuter || !leftInner) return null;

  const rightCenter = {
    x: (rightOuter.x + rightInner.x) / 2,
    y: (rightOuter.y + rightInner.y) / 2
  };
  const leftCenter = {
    x: (leftOuter.x + leftInner.x) / 2,
    y: (leftOuter.y + leftInner.y) / 2
  };
  let dx = leftCenter.x - rightCenter.x;
  let dy = leftCenter.y - rightCenter.y;
  const length = Math.hypot(dx, dy);
  if (!Number.isFinite(length) || length < 0.02) return null;

  dx /= length;
  dy /= length;
  // Keep the axis direction consistent in the unmirrored camera image.
  if (dx < 0) {
    dx *= -1;
    dy *= -1;
  }
  return { x: dx, y: dy, angleDeg: Math.atan2(dy, dx) * 180 / Math.PI };
}

export function calculateRelativeIris(landmarks, outerIndex, innerIndex, irisIndex, faceAxis = null) {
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
  const hx = finite(faceAxis?.x) ?? 1;
  const hy = finite(faceAxis?.y) ?? 0;
  const axisLength = Math.hypot(hx, hy);
  if (!Number.isFinite(axisLength) || axisLength < 0.5) {
    return { horizontal: null, vertical: null, eyeWidth, axisAngleDeg: null };
  }
  const horizontalAxisX = hx / axisLength;
  const horizontalAxisY = hy / axisLength;
  // Perpendicular axis points down in the camera image for an upright face.
  const verticalAxisX = -horizontalAxisY;
  const verticalAxisY = horizontalAxisX;
  const irisOffsetX = px - centerX;
  const irisOffsetY = py - centerY;

  return {
    // Positive = toward the left side of the unmirrored camera image.
    horizontal: -(irisOffsetX * horizontalAxisX + irisOffsetY * horizontalAxisY) / eyeWidth,
    vertical: (irisOffsetX * verticalAxisX + irisOffsetY * verticalAxisY) / eyeWidth,
    eyeWidth,
    axisAngleDeg: Math.atan2(dy, dx) * 180 / Math.PI
  };
}
