# VisionX dashboard

Run `make api` and `make dashboard` from the repository root in separate terminals. Open http://localhost:8501. Set `API_URL` to use a hosted backend. Make and Docker Compose both launch `src/dashboard/app.py`.

## Where to make changes

| Location | Responsibility |
| --- | --- |
| `app.py` | Page configuration, favicon, and viewer startup |
| `settings.py` | API URL, disease labels, upload limit, and file paths |
| `state.py` | Image loading, session state, prediction results, and Grad-CAM caching |
| `services/api_client.py`, `services/images.py` | FastAPI requests and Pillow image decoding |
| `components/controller.py` | Streamlit reruns and event dispatch |
| `components/bridge.py`, `components/events.py` | Validate component events and pass typed selections to the controller |
| `before_upload.py` | Register the custom component under its original Streamlit identity |
| `components/viewer/` | The component template, viewer interactions, stylesheet, and the fonts referenced by that stylesheet |
| `components/viewer/i18n/copy.js` | Shared English/Korean copy and disease labels. Context-specific messages remain alongside their existing handlers in viewer.js. |
| `assets/` | Page icons and the sample X-ray |

The viewer's HTML is served by Streamlit as part of the registered component. The same viewer handles onboarding, loaded images, analysis and review. The browser maintains the interactive divider, zoom/pan, theme, language, patient details, reviewer assessment, and print dialog across ordinary Streamlit reruns.

Upload one PNG/JPEG up to 10 MB, one DICOM up to 17 MB, or choose the sample. **Analyze image** submits the original bytes to `/predict`. The results list shows all 14 scores and the API's threshold decisions. The dashboard fetches Grad-CAM from `/gradcam` per finding and caches responses for the current study. A successful replacement resets the study. Streamlit, Requests and Pillow provide the frontend runtime. The backend runs separately.

## DICOM

`src/api/dicom.py` is the only DICOM reader; the API and the dashboard both use it. The dashboard converts a DICOM to one PNG and uses that same PNG for the preview, the model, Grad-CAM and the PDF. The header and the original file name are dropped.

Supported: one uncompressed grayscale image with modality CR, DX, RG, OT or none. Rejected with an English/Korean message: CT, MRI and other modalities, several frames, color, unsupported compression, rotated images, and files marked `BurnedInAnnotation = YES`. Text printed on an image without that mark cannot be detected.

## PDF report

`services/report.py` writes the PDF on the server with embedded Korean fonts. Page 1 is a summary and each chosen finding gets its own page. Zoom, brightness, invert and opacity never change the report.
