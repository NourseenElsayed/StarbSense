/**
 * Aggregate per-frame SVM labels conservatively.
 * Requires at least five evaluated frames, 70% coverage of captured frames,
 * and 60% agreement for the leading label. SVM votes are not probabilities.
 */
export function aggregateSessionPredictions(frameResults, task, capturedFrameCount) {
  const taskResults = frameResults.map(frame => frame[task]).filter(Boolean);
  const skipped = taskResults.find(result => result.model_evaluation_skipped);
  if (skipped) {
    return { task, predicted_label: "inconclusive", vote_counts: {}, evaluated_frames: 0,
      captured_frames: capturedFrameCount, model_evaluation_skipped: true, reason: skipped.reason || "" };
  }
  const predictions = taskResults.filter(result => typeof result.predicted_label === "string");
  const voteCounts = {};
  for (const result of predictions) voteCounts[result.predicted_label] = (voteCounts[result.predicted_label] || 0) + 1;
  const ranked = Object.entries(voteCounts).sort((a, b) => b[1] - a[1]);
  const minimumFrames = Math.max(5, Math.ceil(Math.max(0, capturedFrameCount) * 0.7));
  const leadingShare = predictions.length && ranked.length ? ranked[0][1] / predictions.length : 0;
  const uniqueLead = ranked.length > 0 && (ranked.length === 1 || ranked[0][1] > ranked[1][1]);
  const accepted = predictions.length >= minimumFrames && uniqueLead && leadingShare >= 0.6;
  return {
    task, predicted_label: accepted ? ranked[0][0] : "inconclusive",
    vote_counts: voteCounts, evaluated_frames: predictions.length,
    captured_frames: capturedFrameCount, model_evaluation_skipped: false,
    consensus_ratio: Number(leadingShare.toFixed(3)),
    reason: accepted ? "" : "Insufficient evaluated-frame coverage or vote agreement."
  };
}
