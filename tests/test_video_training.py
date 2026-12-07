import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from tools.train_video_sequence import extract_recording_features


class VideoSequenceTrainingTests(unittest.TestCase):
    def test_extracts_temporal_features_from_ordered_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recording.csv"
            rows = []
            for index in range(12):
                rows.append({
                    "elapsed_ms": index * 120,
                    "task_index": 1,
                    "left_iris_horizontal_relative": index * 0.01,
                    "left_iris_vertical_relative": 0.0,
                    "right_iris_horizontal_relative": index * 0.005,
                    "right_iris_vertical_relative": 0.0,
                    "head_rotation_x_proxy_deg": 0.0,
                    "head_rotation_y_proxy_deg": 0.0,
                    "head_rotation_z_proxy_deg": 0.0,
                    "target_x_percent": 50,
                    "target_y_percent": 50,
                })
            pd.DataFrame(rows).to_csv(path, index=False)
            features = extract_recording_features(path)

        self.assertEqual(features["recording_frame_count"], 12.0)
        self.assertEqual(features["paired_iris_frame_count"], 12.0)
        self.assertTrue(np.isfinite(features["task_1_left_speed_mean"]))
        self.assertGreater(features["task_1_left_speed_mean"], 0)
        self.assertTrue(np.isnan(features["task_2_left_iris_horizontal_relative_mean"]))

    def test_rejects_recording_without_enough_paired_iris_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "short.csv"
            pd.DataFrame([{
                "elapsed_ms": index * 120,
                "task_index": 1,
                "left_iris_horizontal_relative": 0.1,
                "left_iris_vertical_relative": 0.1,
                "right_iris_horizontal_relative": np.nan,
                "right_iris_vertical_relative": np.nan,
            } for index in range(9)]).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "paired valid iris frames"):
                extract_recording_features(path)


if __name__ == "__main__":
    unittest.main()
