from flask import Flask, jsonify, request
from pathlib import Path
import base64
import csv
import os
import importlib.util
import tempfile

import cv2
import joblib
import numpy as np

from analyze_starb_sense import analyze

app = Flask(__name__)

ROOT_DIR = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("STARBSENSE_MODEL_DIR", str(ROOT_DIR / "models"))).expanduser()
NASNET_MODEL_PATH = Path(os.environ.get(
    "STARBSENSE_NASNET_MODEL_PATH",
    str(MODEL_DIR / "mendeley" / "NASNETLARGE.tflite")
)).expanduser()
MAX_ROWS = 5000
MAX_IMAGE_PIXELS = 20_000_000
# Keep uploads below Vercel's standard function request-body limit.
MAX_UPLOAD_BYTES = int(os.environ.get("STARBSENSE_MAX_UPLOAD_BYTES", str(4 * 1024 * 1024)))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
ALLOWED_ORIGIN = os.environ.get("STARBSENSE_ALLOWED_ORIGIN", "http://127.0.0.1:5173")
_IMAGE_MODELS_CACHE = None
_MENDELEY_NASNET = None

CHART_FILES = {
    "face_detection_chart": "face_detection_by_task.png",
    "iris_coordinates_chart": "iris_coordinates_over_time.png",
    "relative_iris_chart": "relative_iris_over_time.png",
    "head_rotation_chart": "head_rotation_over_time.png",
    "relative_iris_task_chart": "relative_iris_by_task.png",
    "lighting_quality_chart": "lighting_quality_over_time.png",
    "task_group_chart": "technical_data_availability_by_task_group.png",
}

MODEL_FILES = {
    "binary": "binary_grouped_hog_svm.joblib",
    "five_class": "five_class_hog_svm.joblib",
}

MODEL_LABELS = {
    "binary": ["strabismus", "strabismus_free"],
    "five_class": ["esotropia", "exotropia", "hypertropia", "hypotropia", "normal"],
}


@app.after_request
def add_headers(response):
    origin = request.headers.get("Origin")
    if origin == ALLOWED_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "Request is too large. Reduce the session sample count or image size."}), 413


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "StarbSense research analysis server",
        "api_version": 1,
        "deployment": "vercel" if os.environ.get("VERCEL") else "self-hosted",
    })


@app.get("/api/deployment-health")
def deployment_health():
    """Report runtime and artifact availability without implying clinical readiness."""
    binary_missing = [
        filename for filename in MODEL_FILES.values()
        if not (MODEL_DIR / filename).is_file()
    ]
    return jsonify({
        "api": "ok",
        "deployment": "vercel" if os.environ.get("VERCEL") else "self-hosted",
        "binary_and_five_class_models": {
            "available": not binary_missing,
            "missing_files": binary_missing,
        },
        "mendeley_nasnet": {
            "available": NASNET_MODEL_PATH.is_file(),
            "path_configured": bool(os.environ.get("STARBSENSE_NASNET_MODEL_PATH"))
                or (NASNET_MODEL_PATH == MODEL_DIR / "mendeley" / "NASNETLARGE.tflite"),
            "class_mapping_verified": False,
        },
        "clinical_validation": False,
        "note": "Technical availability only; no output is a diagnosis or validated screening result.",
    })


def load_image_models():
    """Load local, user-installed model artifacts once per server process."""
    global _IMAGE_MODELS_CACHE
    if _IMAGE_MODELS_CACHE is not None:
        return _IMAGE_MODELS_CACHE

    missing = [
        filename for filename in MODEL_FILES.values()
        if not (MODEL_DIR / filename).is_file()
    ]
    if missing:
        raise FileNotFoundError(
            "Model files are not installed on this API host. Place the trained artifacts "
            "under STARBSENSE_MODEL_DIR (default: the project's models/ directory)."
        )

    loaded = {}
    for task, filename in MODEL_FILES.items():
        artifact = joblib.load(MODEL_DIR / filename)
        if not isinstance(artifact, dict) or "model" not in artifact:
            raise ValueError(f"Invalid model artifact: {filename}")
        expected_labels = MODEL_LABELS[task]
        artifact_labels = list(map(str, artifact.get("labels", [])))
        model_labels = list(map(str, getattr(artifact["model"], "classes_", [])))
        if artifact_labels != expected_labels or model_labels != expected_labels:
            raise ValueError(
                f"Class-label contract mismatch in {filename}: "
                f"artifact={artifact_labels}, estimator={model_labels}, expected={expected_labels}"
            )
        loaded[task] = artifact
    _IMAGE_MODELS_CACHE = loaded
    return loaded


def extract_eye_pair_features(image_bytes):
    """Apply the 96x96 grayscale HOG representation used by the baselines."""
    encoded = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("The uploaded file is not a readable image.")

    height, width = image.shape[:2]
    if height < 32 or width < 32:
        raise ValueError("Image is too small. Upload a clear, tightly cropped eye-pair image.")
    if height * width > MAX_IMAGE_PIXELS:
        raise ValueError("Image dimensions are too large. Resize the image before uploading.")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA)
    hog = cv2.HOGDescriptor((96, 96), (16, 16), (8, 8), (8, 8), 9)
    features = hog.compute(resized)
    if features is None or features.size != 4356:
        raise ValueError("Could not calculate the expected image features.")
    return features.reshape(1, -1)


@app.get("/api/model-health")
def model_health():
    missing = [
        filename for filename in MODEL_FILES.values()
        if not (MODEL_DIR / filename).is_file()
    ]
    return jsonify({
        "available": not missing,
        "tasks": list(MODEL_FILES.keys()) if not missing else [],
        "missing_files": missing,
        "message": "Models ready." if not missing else "Install the trained model files on the API host under STARBSENSE_MODEL_DIR.",
    })


@app.post("/api/model-predict")
def predict_eye_pair_image():
    if "image" not in request.files:
        return jsonify({"error": "Choose an eye-pair image to upload."}), 400

    image_file = request.files["image"]
    if not image_file.filename:
        return jsonify({"error": "Choose an image file first."}), 400
    if not (image_file.mimetype or "").startswith("image/"):
        return jsonify({"error": "The selected file must be an image."}), 400

    task = request.form.get("task", "binary")
    if task != "both" and task not in MODEL_FILES:
        return jsonify({"error": "Choose a supported research model."}), 400

    # Static-image baselines have not been validated on webcam-derived crops.
    # Keep live-session requests explicitly inconclusive instead of presenting
    # unsupported model labels as if they were reliable session results.
    source = request.form.get("source", "static_image")
    if source not in {"static_image", "live_session"}:
        return jsonify({"error": "Choose a supported image source."}), 400
    if source == "live_session":
        reason = (
            "Live webcam inference is disabled: the available classifiers were trained "
            "on static image datasets and have not been validated on StarbSense webcam "
            "crops or against independent clinical reference assessments."
        )
        skipped = {
            model_task: {
                "task": model_task,
                "model_evaluation_skipped": True,
                "reason": reason,
            }
            for model_task in (list(MODEL_FILES) if task == "both" else [task])
        }
        response = {"task": task, "image_stored": False}
        if task == "both":
            response["predictions"] = skipped
        else:
            response.update(skipped[task])
        return jsonify(response)

    image_bytes = image_file.read()
    if not image_bytes:
        return jsonify({"error": "The selected image is empty."}), 400

    try:
        models = load_image_models()
        features = extract_eye_pair_features(image_bytes)
        selected_tasks = list(MODEL_FILES) if task == "both" else [task]
        predictions = {}

        for model_task in selected_tasks:
            model = models[model_task]["model"]
            predicted_label = str(model.predict(features)[0])
            raw_scores = np.asarray(model.decision_function(features)).reshape(-1).tolist()
            labels = list(map(str, model.classes_))
            if len(labels) == 2 and len(raw_scores) == 1:
                margin = float(raw_scores[0])
                score_by_label = {
                    labels[0]: round(-margin, 5),
                    labels[1]: round(margin, 5),
                }
            elif len(labels) == len(raw_scores):
                score_by_label = {
                    label: round(float(score), 5)
                    for label, score in zip(labels, raw_scores)
                }
            else:
                raise ValueError(f"The {model_task} model returned an unexpected decision-score shape.")

            predictions[model_task] = {
                "task": model_task,
                "predicted_label": predicted_label,
                "decision_scores": score_by_label,
                "score_type": "SVM decision score (not a probability or confidence)",
            }

        response = {
            "task": task,
            "model_input": "one pre-cropped eye-pair image, resized to 96x96 grayscale HOG features",
            "image_stored": False,
            "interpretation": (
                "Experimental image-model output only. These static-image baselines "
                "have not been validated on live webcam crops or against an independent "
                "clinical reference standard. They cannot diagnose or rule out strabismus."
            ),
        }
        if task == "both":
            response["predictions"] = predictions
        else:
            response.update(predictions[task])
        return jsonify(response)
    except FileNotFoundError as error:
        return jsonify({"error": str(error)}), 503
    except (ValueError, KeyError) as error:
        return jsonify({"error": str(error)}), 400
    except Exception:
        app.logger.exception("StarbSense image-model inference failed")
        return jsonify({"error": "Image-model inference failed. Check the Python server terminal."}), 500


def load_mendeley_nasnet():
    """Load the Mendeley NASNet TFLite artifact once; outputs remain unlabeled."""
    global _MENDELEY_NASNET
    if _MENDELEY_NASNET is not None:
        return _MENDELEY_NASNET

    model_path = NASNET_MODEL_PATH
    if not model_path.is_file():
        raise FileNotFoundError("Mendeley NASNet model file is missing.")

    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError as error:
        raise FileNotFoundError(
            "NASNet runtime is not installed. Install requirements-nasnet.txt for local NASNet inference."
        ) from error

    interpreter = Interpreter(model_path=str(model_path), num_threads=2)
    interpreter.allocate_tensors()
    inputs = interpreter.get_input_details()
    outputs = interpreter.get_output_details()

    if not inputs or not outputs:
        raise ValueError("NASNet model has no input or output tensors.")

    input_shape = tuple(int(x) for x in inputs[0]["shape"])
    if input_shape != (1, 331, 331, 3):
        raise ValueError(f"Unexpected NASNet input shape: {input_shape}")

    _MENDELEY_NASNET = {
        "interpreter": interpreter,
        "input": inputs[0],
        "output": outputs[0],
    }
    return _MENDELEY_NASNET


def predict_mendeley_nasnet(image_bytes):
    """Run the original NASNet RGB/331 preprocessing; do not infer class names."""
    image = cv2.imdecode(
        np.frombuffer(image_bytes, dtype=np.uint8),
        cv2.IMREAD_COLOR
    )
    if image is None:
        raise ValueError("The captured image could not be decoded.")

    height, width = image.shape[:2]
    if height < 32 or width < 32 or height * width > MAX_IMAGE_PIXELS:
        raise ValueError("Captured image dimensions are outside the accepted range.")

    image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(image_rgb, (331, 331), interpolation=cv2.INTER_LINEAR)
    tensor = resized.astype(np.float32) / 127.5 - 1.0
    tensor = np.expand_dims(tensor, axis=0)

    model = load_mendeley_nasnet()
    interpreter = model["interpreter"]
    interpreter.set_tensor(model["input"]["index"], tensor)
    interpreter.invoke()

    output = np.asarray(
        interpreter.get_tensor(model["output"]["index"]),
        dtype=np.float64
    ).reshape(-1)

    if output.size != 2 or not np.all(np.isfinite(output)):
        raise ValueError("NASNet returned an unexpected output vector.")

    return [round(float(value), 7) for value in output]


@app.get("/api/mendeley-nasnet-health")
def mendeley_nasnet_health():
    model_path = NASNET_MODEL_PATH
    return jsonify({
        "available": model_path.is_file(),
        "runtime_installed": importlib.util.find_spec("ai_edge_litert") is not None,
        "model": "Mendeley NASNetLARGE TFLite",
        "input": "331x331 RGB float32, scaled to [-1, 1]",
        "output_count": 2,
        "class_order": "unverified; raw outputs only",
        "clinical_validation": "not established"
    })


@app.post("/api/mendeley-nasnet-predict")
def mendeley_nasnet_predict():
    if "image" not in request.files:
        return jsonify({"error": "No captured eye image was supplied."}), 400

    image_file = request.files["image"]
    if not image_file.filename or not (image_file.mimetype or "").startswith("image/"):
        return jsonify({"error": "A valid captured image is required."}), 400

    image_bytes = image_file.read()
    if not image_bytes:
        return jsonify({"error": "The captured image is empty."}), 400

    try:
        values = predict_mendeley_nasnet(image_bytes)
        return jsonify({
            "task": "mendeley_nasnet",
            "output_vector": values,
            "output_meaning": "Unlabeled model outputs; class order and calibration are unverified.",
            "model_input": "automatic camera eye-region crop, RGB 331x331, NASNet preprocessing",
            "image_stored": False,
            "interpretation": "Experimental research output only; not a diagnosis or validated screening result."
        })
    except FileNotFoundError as error:
        return jsonify({"error": str(error)}), 503
    except (ValueError, KeyError) as error:
        return jsonify({"error": str(error)}), 400
    except Exception:
        app.logger.exception("Mendeley NASNet inference failed")
        return jsonify({"error": "NASNet inference failed. Check the Python server terminal."}), 500


@app.post("/api/analyze")
def analyze_session():
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object."}), 400

    rows = payload.get("samples")

    if not isinstance(rows, list) or not rows:
        return jsonify({"error": "No session samples were provided."}), 400

    if len(rows) > MAX_ROWS:
        return jsonify({
            "error": f"Too many samples. Maximum allowed: {MAX_ROWS}."
        }), 413

    if not all(isinstance(row, dict) for row in rows):
        return jsonify({"error": "Every sample must be an object."}), 400

    if any(len(row) > 100 for row in rows):
        return jsonify({"error": "A sample contains too many fields."}), 400

    columns = list(dict.fromkeys(
        key
        for row in rows
        for key in row.keys()
        if isinstance(key, str)
    ))

    if not columns:
        return jsonify({"error": "No sample columns were provided."}), 400

    try:
        with tempfile.TemporaryDirectory(prefix="starbsense_") as temp_dir:
            csv_path = Path(temp_dir) / "session.csv"

            with csv_path.open(
                "w", newline="", encoding="utf-8-sig"
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=columns,
                    extrasaction="ignore",
                )
                writer.writeheader()
                writer.writerows(rows)

            summary, output_dir = analyze(csv_path)
            result = dict(summary)
            result["python_analysis"] = True

            for key, filename in CHART_FILES.items():
                image_path = output_dir / filename
                if image_path.is_file():
                    encoded = base64.b64encode(
                        image_path.read_bytes()
                    ).decode("ascii")
                    result[key] = f"data:image/png;base64,{encoded}"

            return jsonify(result)

    except (ValueError, KeyError, csv.Error) as error:
        return jsonify({"error": str(error)}), 400
    except Exception:
        app.logger.exception("StarbSense analysis failed")
        return jsonify({
            "error": "Analysis failed. Check the Python server terminal."
        }), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
