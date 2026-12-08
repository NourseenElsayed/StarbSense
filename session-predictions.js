/**
 * Aggregate all per-frame SVM outputs using the mean signed decision score.
 * SVM decision scores are uncalibrated margins, not probabilities.
 */
export function aggregateSessionPredictions(frameResults, task, capturedFrameCount) {
  const taskResults = frameResults.map(frame => frame[task]).filter(Boolean);
  const skipped = taskResults.find(result => result.model_evaluation_skipped);
  if (skipped) {
    return {
      task, predicted_label: "inconclusive", vote_counts: {}, average_decision_scores: {},
      evaluated_frames: 0, captured_frames: capturedFrameCount,
      model_evaluation_skipped: true, reason: skipped.reason || ""
    };
  }

  const predictions = taskResults.filter(result => typeof result.predicted_label === "string");
  const voteCounts = {};
  for (const result of predictions) {
    voteCounts[result.predicted_label] = (voteCounts[result.predicted_label] || 0) + 1;
  }

  const scoreResults = predictions.filter(result =>
    result.decision_scores && typeof result.decision_scores === "object" &&
    Object.values(result.decision_scores).some(Number.isFinite)
  );
  const scoreSums = {};
  const scoreCounts = {};
  for (const result of scoreResults) {
    for (const [label, rawScore] of Object.entries(result.decision_scores)) {
      const score = Number(rawScore);
      if (!Number.isFinite(score)) continue;
      scoreSums[label] = (scoreSums[label] || 0) + score;
      scoreCounts[label] = (scoreCounts[label] || 0) + 1;
    }
  }

  const averageScores = Object.fromEntries(
    Object.keys(scoreSums).map(label => [
      label,
      Number((scoreSums[label] / scoreCounts[label]).toFixed(5))
    ])
  );
  const scoreRanking = Object.entries(averageScores).sort((a, b) => b[1] - a[1]);
  const voteRanking = Object.entries(voteCounts).sort((a, b) => b[1] - a[1]);
  const hasScores = scoreRanking.length > 1;
  const ranking = hasScores ? scoreRanking : voteRanking;
  const uniqueLead = ranking.length > 0 &&
    (ranking.length === 1 || ranking[0][1] > ranking[1][1]);
  const leadingShare = predictions.length && voteRanking.length
    ? voteRanking[0][1] / predictions.length
    : 0;
  const minimumFrames = Math.max(5, Math.ceil(Math.max(0, capturedFrameCount) * 0.7));
  const accepted = predictions.length >= minimumFrames && uniqueLead &&
    (hasScores || leadingShare >= 0.6);

  return {
    task,
    predicted_label: accepted ? ranking[0][0] : "inconclusive",
    vote_counts: voteCounts,
    average_decision_scores: averageScores,
    evaluated_frames: predictions.length,
    captured_frames: capturedFrameCount,
    model_evaluation_skipped: false,
    consensus_ratio: Number(leadingShare.toFixed(3)),
    reason: accepted ? "" : "Insufficient evaluated-frame coverage or no clear average-score lead."
  };
}
