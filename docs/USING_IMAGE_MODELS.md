# StarbSense image-model inference from live sessions

1. Download `starbsense_trained_baselines.zip`.
2. From the repository root, install dependencies and the model files:

```powershell
python -m pip install -r requirements.txt
python tools/install_trained_models.py "$env:USERPROFILE\Downloads\starbsense_trained_baselines.zip"

# Optional: only if enabling local NASNet inference
# python -m pip install -r requirements-nasnet.txt
```

3. Start the backend in one PowerShell window: `python server.py`.
4. Start the frontend in a second window: `npm install` then `npm run dev`.
5. Open the Vite address shown in the terminal, allow camera access, and complete the guided session. StarbSense automatically crops eye-pair images from the live camera at protocol stages. Live-camera classification is currently paused: the static-image HOG-SVM baselines have not been validated on webcam crops against clinical reference labels. The live session still records experimental MediaPipe tracking measurements. The separate image-upload experiment remains available for research exploration only; its output is a dataset label, not a person's diagnosis or a validated screening result.

## Image requirements

- The browser captures one eye-pair crop at eligible protocol stages from the live camera stream.
- The app analyzes up to 17 valid protocol-stage crops; fewer are analyzed if fewer valid crops were captured.
- Each crop is sent to the same-origin `/api` service as JPEG. The browser limits each crop to 4 MiB to remain below Vercel's standard 4.5 MB function request-body limit, including multipart overhead.
- The server decodes the image in memory, converts it to grayscale, resizes it to 96×96, computes HOG features, and passes those features to the selected SVM.
- Submitted crop bytes are processed in memory and are not written to disk by the prediction endpoint.
- The app summarizes per-frame predicted labels by majority vote. Ties are reported as inconclusive; raw SVM decision scores are not probabilities or confidence values.

## Important boundary

The image classifiers were trained as exploratory baselines on external static-image datasets, then are applied experimentally to cropped eye-pair images from a live session. This camera-to-dataset domain transfer has not been validated. The result is not a clinical test and cannot diagnose or exclude strabismus or determine whether someone needs medical care.
