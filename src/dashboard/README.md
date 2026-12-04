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
| `assets/` | Page icons |
| `components/viewer/assets/` | Bundled sample X-ray |

The viewer's HTML is served by Streamlit as part of the registered component. The same viewer handles onboarding, loaded images, analysis and review. The browser maintains the interactive divider, zoom/pan, theme, language, patient details, reviewer assessment, and print dialog across ordinary Streamlit reruns.

Upload one PNG/JPEG up to 10 MB, or choose the sample. **Analyze image** submits the original bytes to `/predict`. The results list shows all 14 scores and the API's threshold decisions. `/predict` also computes a Top-1 overlay, which the dashboard currently discards. The dashboard fetches maps separately from `/gradcam` per finding and caches responses for the current study. Prediction failures retain the image but clear results; map failures retain scores but clear the overlay. A successful replacement resets the study. Streamlit, Requests and Pillow provide the frontend runtime. The backend runs separately.

See the [dashboard documentation](../../docs/dashboard/README.md) for configuration, deployment, user workflow and verification.
