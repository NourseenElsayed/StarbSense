import io
import unittest
from unittest.mock import patch

import numpy as np

from server import app


class FakeSvm:
    classes_ = np.array(["strabismus", "strabismus_free"])

    def predict(self, _features):
        return np.array(["strabismus"])

    def decision_function(self, _features):
        return np.array([0.73])


class ImageModelApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_model_health_reports_missing_local_artifacts(self):
        with patch("server.MODEL_DIR") as model_dir:
            model_dir.__truediv__.return_value.is_file.return_value = False
            response = self.client.get("/api/model-health")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["available"])

    def test_deployment_health_reports_runtime_state_without_claiming_validation(self):
        response = self.client.get("/api/deployment-health")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["api"], "ok")
        self.assertFalse(result["clinical_validation"])
        self.assertFalse(result["mendeley_nasnet"]["class_mapping_verified"])

    def test_nasnet_health_keeps_class_order_unverified(self):
        response = self.client.get("/api/mendeley-nasnet-health")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["class_order"], "unverified; raw outputs only")
        self.assertFalse(result["clinical_validation"] == "established")

    def test_rejects_missing_image(self):
        response = self.client.post("/api/model-predict", data={"task": "binary"})
        self.assertEqual(response.status_code, 400)

    def test_rejects_unknown_task(self):
        response = self.client.post(
            "/api/model-predict",
            data={"task": "not-a-model", "image": (io.BytesIO(b"image"), "eye.jpg", "image/jpeg")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_live_camera_crop_runs_both_experimental_models(self):
        class FakeFiveClassSvm:
            classes_ = np.array(["esotropia", "exotropia", "hypertropia", "hypotropia", "normal"])

            def predict(self, _features):
                return np.array(["exotropia"])

            def decision_function(self, _features):
                return np.array([0.1, 0.8, -0.1, -0.2, -0.3])

        artifacts = {
            "binary": {"model": FakeSvm()},
            "five_class": {"model": FakeFiveClassSvm()},
        }
        with patch("server.load_image_models", return_value=artifacts):
            with patch("server.extract_eye_pair_features", return_value=np.zeros((1, 4356))):
                response = self.client.post(
                    "/api/model-predict",
                    data={
                        "task": "both",
                        "image": (
                            io.BytesIO(b"fake-webcam-crop"),
                            "starbsense-session-eye-pair-both.jpg",
                            "image/jpeg",
                        ),
                    },
                    content_type="multipart/form-data",
                )
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["predictions"]["binary"]["predicted_label"], "strabismus")
        self.assertEqual(result["predictions"]["five_class"]["predicted_label"], "exotropia")
        self.assertFalse(result["image_stored"])
        self.assertIn("not a probability", result["predictions"]["binary"]["score_type"])


    def test_returns_model_label_and_signed_raw_decision_scores(self):
        artifact = {"model": FakeSvm()}
        with patch("server.load_image_models", return_value={"binary": artifact}), \
             patch("server.extract_eye_pair_features", return_value=np.zeros((1, 4356))):
            response = self.client.post(
                "/api/model-predict",
                data={
                    "task": "binary",
                    "image": (io.BytesIO(b"fake-image-bytes"), "eye-pair.jpg", "image/jpeg"),
                },
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual(result["predicted_label"], "strabismus")
        self.assertEqual(result["decision_scores"]["strabismus"], -0.73)
        self.assertEqual(result["decision_scores"]["strabismus_free"], 0.73)
        self.assertFalse(result["image_stored"])
        self.assertIn("not a probability", result["score_type"])

    def test_reports_models_not_installed_without_loading(self):
        with patch("server.load_image_models", side_effect=FileNotFoundError("install models")):
            response = self.client.post(
                "/api/model-predict",
                data={
                    "task": "binary",
                    "image": (io.BytesIO(b"fake-image-bytes"), "eye-pair.jpg", "image/jpeg"),
                },
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
