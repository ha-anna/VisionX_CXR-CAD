[English](README.md) | [한국어](README.ko.md)

# VisionX dashboard

Run `make api` and `make dashboard` from the repository root in separate terminals. Open [http://localhost:8501](http://localhost:8501). Set `API_URL` to use a hosted backend. Make and Docker Compose both launch `src/dashboard/app.py`.

## Where to make changes

| Location | Responsibility |
| --- | --- |
| `app.py` | Page configuration, favicon, and viewer startup |
| `settings.py` | API URL, disease labels, upload limits, and file paths |
| `state.py` | Image loading, session state, prediction results, Grad-CAM caching, and report generation state |
| `services/api_client.py` | FastAPI requests and response handling |
| `services/images.py` | Image decoding and DICOM conversion |
| `services/report.py` | PDF report generation |
| `components/controller.py` | Streamlit reruns and event dispatch |
| `components/bridge.py`, `components/events.py` | Component event validation and typed event handling |
| `before_upload.py` | Register the custom component under its original Streamlit identity |
| `components/viewer/` | Component template, viewer interactions, stylesheets, and fonts |
| `components/viewer/i18n/copy.js` | Shared English/Korean translations and disease labels |
| `assets/` | Page icons |
| `components/viewer/assets/` | Bundled sample X-ray |

## Viewer behavior

The viewer's HTML is served by Streamlit as part of the registered component. The same viewer handles onboarding, loaded images, analysis, and review.

The browser maintains the interactive divider, zoom and pan, image adjustments, theme, language, patient details, reviewer assessment, and PDF report dialog across ordinary Streamlit reruns.

Upload one PNG/JPEG up to 10 MB, one DICOM up to 17 MB, or choose the sample. **Analyze image** submits the image to `/predict`. The results list shows all 14 scores and the API's threshold decisions.

If an upload is clearly in color, the viewer warns that it may not be a chest X-ray. Analysis still runs. The check looks only at color, so a grayscale picture that is not an X-ray gets no warning.

The dashboard calls `/predict` with `include_heatmap=false` and fetches Grad-CAM separately from `/gradcam` per finding, caching successful responses for the current study.

When the selected finding is below its cutoff, a note under the heatmap says that the heatmap is less reliable. On 20 NIH boxes of such findings, the heatmap pointed at the finding once, against about 4 in 10 for flagged findings; the sample is small ([Grad-CAM localisation report](../../docs/results/gradcam_localization_results.md)).

Prediction failures retain the image but clear results. Grad-CAM failures retain scores but clear the overlay. A successful image replacement resets the study.

Streamlit, Requests, and Pillow provide the frontend runtime. The backend runs separately.

## DICOM

`src/api/dicom.py` is the shared DICOM reader used by both the API and the dashboard.

The dashboard converts a DICOM file to PNG and uses the same converted image for the preview, prediction, Grad-CAM, and PDF report. The DICOM header and original filename are discarded from the converted study.

Supported inputs are single-frame, uncompressed grayscale DICOM images with modality CR, DX, RG, OT, or no specified modality.

Unsupported inputs are rejected with an English/Korean error message, including:

- CT, MRI, and other unsupported modalities
- Multi-frame images
- Color images
- Unsupported compression
- Unsupported image orientation
- Files marked `BurnedInAnnotation = YES`

Text embedded in an image without the burned-in annotation marker cannot be automatically detected.

## PDF report

`services/report.py` generates PDF reports on the server with embedded Korean fonts.

The first page contains a summary, followed by individual pages for each selected finding. Grad-CAM responses are retrieved using the existing session-local cache.

Viewer adjustments such as zoom, brightness, contrast, inversion, and overlay opacity do not affect the generated report.

## Documentation

See the [dashboard documentation](../../docs/dashboard/README.md) for architecture, configuration, deployment, local development, user workflow, testing, and operations.