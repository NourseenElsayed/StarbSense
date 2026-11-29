# StarbSense deployment notes

## Current architecture

- Vite builds the browser application into `public/`.
- Vercel serves the generated `public/**` assets from its CDN.
- The root Flask WSGI app is exported as `server.py:app` through `pyproject.toml`; Vercel's Flask framework detection routes requests to Flask.
- The browser calls same-origin `/api/*` routes. Vite proxies these routes to `http://127.0.0.1:5000` during local development.
- `/api/health` checks that Flask starts. `/api/deployment-health` reports whether model files are present. These checks do not establish model accuracy or clinical validity.

## Required deployment checks

After each Vercel deployment, open these endpoints on the deployed domain:

1. `/api/health` — must return HTTP 200 and `status: ok`.
2. `/api/deployment-health` — reports artifact availability.
3. `/api/model-health` — reports the two HOG-SVM artifact files.
4. `/api/mendeley-nasnet-health` — reports the NASNet file and optional runtime.

A successful frontend build or a successful `/api/health` response does not mean the image models are installed.

## Model artifact handling

The model weights are deliberately excluded from Git:

- `models/binary_grouped_hog_svm.joblib`
- `models/five_class_hog_svm.joblib`
- `models/mendeley/NASNETLARGE.tflite`

For a self-hosted Flask process, place the two HOG-SVM files under `models/`. Set `STARBSENSE_MODEL_DIR` if they are stored in another local directory. NASNet is optional; install `requirements-nasnet.txt` and set `STARBSENSE_NASNET_MODEL_PATH` only when its TFLite artifact is available.

**Vercel is not yet configured with an external model store or model-download mechanism.** Setting a path environment variable does not upload a file to Vercel. The model files must be supplied to the deployed runtime through an approved storage/deployment design before the model-health endpoints can report them as available. Do not commit private datasets or large weights merely to make the health check green.

The HOG-SVM files total about 35.5 MB; NASNet alone is about 323 MB. Vercel documents a 500 MB standard uncompressed Python Function bundle limit, with a separate Large Functions beta, and a 4.5 MB standard request/response payload limit. This project caps each browser crop at 4 MiB so multipart overhead stays below the standard request limit. Do not opt into larger payloads or bundle the NASNet artifact without measuring the full deployment bundle and reviewing the account's runtime limits.

## Runtime configuration

Optional environment variables:

| Variable | Purpose |
|---|---|
| `STARBSENSE_MODEL_DIR` | Directory containing the two HOG-SVM `.joblib` files |
| `STARBSENSE_NASNET_MODEL_PATH` | Full path to the NASNet TFLite artifact |
| `STARBSENSE_MAX_UPLOAD_BYTES` | Upload cap; default is 4 MiB |
| `STARBSENSE_ALLOWED_ORIGIN` | Optional CORS origin for a separately hosted frontend; same-origin deployment does not need CORS |

The base `requirements.txt` intentionally excludes the optional TensorFlow Lite runtime. Install `requirements-nasnet.txt` only on a host that actually runs NASNet.

## Verification status

- Frontend build and Python unit tests are covered by GitHub Actions.
- Local model inference has previously been exercised with the local artifacts.
- A live Vercel model-inference test is still required after model artifacts are supplied to the deployed runtime.
- The HOG-SVM camera-crop transfer has not been clinically validated. NASNet's class mapping and calibration remain unverified. No output is a diagnosis, a validated screening result, or a referral decision.
