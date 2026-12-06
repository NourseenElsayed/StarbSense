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
5. Open the Vite address shown in the terminal, allow camera access, and complete the guided session. StarbSense automatically crops eye-pair images at protocol stages and sends each usable crop to /api/model-predict with task=both. The API runs the binary and five-class HOG-SVM baselines on each crop and the browser summarizes per-frame labels by majority vote. These are experimental model outputs only: the models were trained on static images, have not been validated on webcam crops against clinical reference labels, and cannot diagnose or rule out strabismus. The separate image-upload experiment also remains research-only.

## Image requirements

- The browser captures one eye-pair crop at eligible protocol stages from the live camera stream.
- The app analyzes up to 17 valid protocol-stage crops; fewer are analyzed if fewer valid crops were captured.
- Each crop is sent to the same-origin `/api` service as JPEG. The browser limits each crop to 4 MiB to remain below Vercel's standard 4.5 MB function request-body limit, including multipart overhead.
- The server decodes the image in memory, converts it to grayscale, resizes it to 96×96, computes HOG features, and passes those features to the selected SVM.
- Submitted crop bytes are processed in memory and are not written to disk by the prediction endpoint.
- The app summarizes per-frame predicted labels by majority vote. Ties are reported as inconclusive; raw SVM decision scores are not probabilities or confidence values.

## Important boundary

The image classifiers are exploratory baselines trained on external static-image datasets. They are now run on cropped eye-pair images from a live session and their labels are aggregated across frames. This camera-to-dataset domain transfer has not been validated against clinical reference labels. The displayed vote is a model output, not a clinical test; it cannot diagnose or exclude strabismus or determine whether someone needs medical care. SVM decision scores are not probabilities or confidence values.
