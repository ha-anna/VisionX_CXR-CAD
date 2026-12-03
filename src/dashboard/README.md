# VisionX dashboard

From the repository root, run `make api` and `make dashboard` in separate terminals. Open http://localhost:8501. To use a hosted API, set `API_URL` before starting Streamlit. This folder uses the dependencies in the repository's requirements.txt.

Choose a PNG/JPEG chest X-ray or the included sample, then select **Analyze image**. The dashboard calls the FastAPI prediction endpoint only when analysis is requested. The result panel shows each model score and the API's threshold decision. If thresholds were unavailable, all scores remain visible with “Not evaluated.” Replacing the image clears the previous result. The sample uses the same prediction flow.

`app.py` owns session state. `before_upload.py` connects Streamlit to the interface under `before_upload_ui/`. The sample lives in `before_upload_assets/`. `api_client.py`, `settings.py` and `image_utils.py` provide API access, configuration and decoding.

This version includes the original image viewer and prediction results. Grad-CAM controls, reviewer assessment, DICOM decoding and report export are outside this issue.
