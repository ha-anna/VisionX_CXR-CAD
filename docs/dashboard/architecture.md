[English](architecture.md) | [한국어](architecture.ko.md)

# Dashboard architecture

Streamlit owns the page and Python session state. A registered custom component serves the interactive HTML, CSS and JavaScript viewer inside that page. Python sends prediction and Grad-CAM requests to the separately deployed API.

```mermaid
flowchart TD
    B[Browser viewer] <-->|Component events and rendered state| S[Streamlit on Render]
    S <-->|HTTPS: predict and gradcam| A[FastAPI on VPS]
    A --> M[Model inference]
```

The browser does not call the inference API directly. Browser-side sample preloading fetches the bundled sample from the component's own assets.

## Source responsibilities

| Source | Responsibility |
| --- | --- |
| [app.py](../../src/dashboard/app.py) | Page title, favicon and viewer startup |
| [settings.py](../../src/dashboard/settings.py) | API URL, labels, upload limit and asset paths |
| [before_upload.py](../../src/dashboard/before_upload.py) | Register the custom component |
| [controller.py](../../src/dashboard/components/controller.py) | Dispatch events and advance pending work across reruns |
| [bridge.py](../../src/dashboard/components/bridge.py) | Validate component messages and suppress duplicate event IDs |
| [events.py](../../src/dashboard/components/events.py) | Typed image, finding and upload-problem events |
| [state.py](../../src/dashboard/state.py) | Image replacement, prediction state and per-study Grad-CAM cache |
| [api_client.py](../../src/dashboard/services/api_client.py) | HTTP requests and response normalization |
| [images.py](../../src/dashboard/services/images.py) | Pillow image decoding |
| [Viewer directory](../../src/dashboard/components/viewer/) | UI, interactions, fonts, sample and bilingual copy |

Keep the component identity `before_upload.visionx_before_upload` stable. The startup cover and layout rules also refer to this identity.

## Image and prediction lifecycle

1. The browser reads an upload and sends its bytes as Base64 in a component event. The bridge checks the filename extension, encoded size, decoded size and event ID.
2. Python checks the image dimensions against the API's limits (8192 px per side, 16 MP) before decoding, then creates a new image ID, clears the old Grad-CAM cache and stores the original upload bytes in session state. The browser gets the upload itself when it is at most 2048 px and 2 MB, otherwise a JPEG preview of at most 2048 px; the view, preview included, is sent again on every rerun. The API and the PDF report always use the original. Invalid replacement images leave the current study in place and show an upload problem.
3. **Analyze image** changes the phase to `analyzing`. A rerun renders that state before Python performs `/predict`.
4. `/predict` also computes and returns a Top-1 Grad-CAM overlay. The API client reads that field, but the dashboard state does not display or cache it. The API client normalizes the response. Scores must contain exactly the configured 14 labels, with finite numeric values between zero and one; the detection names and Top-1 label are also validated.
5. Successful analysis changes the phase to `done`. Threshold detections are used only when `thresholds_applied` is true. Otherwise the dashboard selects the Top-1 label without claiming a threshold detection.
6. If there are threshold detections, the highest-scoring detected finding starts a `/gradcam` request. Later finding selections request their own map. A missing map is cached as unavailable; request errors remain retryable. Since `/predict` already computed an overlay, this separate request can compute Grad-CAM a second time.

Analysis and finding-selection events must match the current image ID. This prevents an old study's action from being applied to its replacement.

## Failure behavior

A prediction failure keeps the uploaded image but clears prediction results and shows an analysis error. A Grad-CAM failure keeps prediction scores, clears the overlay and shows a map error. An invalid replacement upload leaves the current study intact. These are distinct transitions; results are not universally preserved after every failure.

## State and persistence

Python holds the upload, rendered study state and per-finding map cache in `st.session_state`. A successful image replacement resets the study and map cache. The browser holds view controls, language, theme, review assessment and optional study details in its component state. These are not a saved patient-record system; do not rely on them surviving a reload, component remount, reconnect or service deployment.

The API request functions send image data and, for Grad-CAM, a finding name. They do not send the optional browser-entered study details or reviewer assessment. Print export uses the browser's print dialog.

## Startup and sample loading

The Docker build runs [the startup-cover patch](../../scripts/patch_streamlit_loading.py) against the pinned Streamlit version. The outer cover waits for a same-origin `visionx:viewer-ready` message from the registered viewer iframe. A delayed startup exposes a **Show application** fallback.

The viewer also coordinates its own startup and preloads the bundled sample after readiness. Sample registration and model analysis are separate actions. Loading indicators improve feedback; they do not reduce API inference time.
