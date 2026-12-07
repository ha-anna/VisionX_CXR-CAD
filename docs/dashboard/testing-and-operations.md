[English](testing-and-operations.md) | [한국어](testing-and-operations.ko.md)

# Dashboard testing and operations

## Release checklist

Use the bundled sample or synthetic/de-identified fixtures. Record the dashboard commit, API/model version, browser, date and actual outcome when running these checks; the checklist itself is not a record of passed tests.

| Check | Expected behavior |
| --- | --- |
| Initial visit and refresh | Startup cover clears; fonts, icons and viewer load |
| Sample selection | Image becomes visible and ready; prediction waits for Analyze |
| Valid PNG and JPEG | Metadata and image render; analysis can start |
| Valid DICOM (`samples/sample-xray.dcm`) | Converted image renders as "DICOM X-ray"; analysis and Grad-CAM work |
| Unsupported DICOM (CT, multi-frame, compressed, burned-in) | Specific error in English and Korean; current study kept |
| Patient details | Study date defaults to today; future dates cannot be saved |
| Invalid uploads | Empty, unsupported, corrupt, oversized and multi-file inputs show an error |
| Analysis | Busy state appears, then 14 scores or a specific error |
| Finding selection | Selected finding and map match; cached selections avoid another successful fetch |
| Missing Grad-CAM | Viewer shows unavailable rather than an old overlay |
| Replacement | Cancel keeps current study; confirm clears old results, details and maps |
| Same-file replacement | New study ID and reset behavior still apply |
| Invalid replacement | Current study remains available after dismissing the error |
| English and Korean | Controls, statuses and errors update in both languages |
| Light and dark viewer | Text, controls and overlays remain legible |
| PDF report | Downloads; summary and one page per chosen finding; Korean text renders; heatmap note names DenseNet-121, all folds |
| Separate browser sessions | Uploaded studies and map caches are not mixed |
| Prediction failure | Image remains; prediction results clear and the analysis error appears |
| Grad-CAM failure | Scores remain; overlay clears and the map error appears |
| Service failure | API timeout, unavailability and rejection show useful error states |

Use controlled mocks or a test environment for rate-limit and busy-response checks rather than deliberately exhausting production inference capacity.

## Automated checks

From the repository root:

```bash
make lint
make format-check
make test
```

The current `tests/` files cover API uploads, DICOM handling, per-client rate limiting, the inference slot, API response schemas, preprocessing, report building and study-date validation. They do not establish browser behavior for the Streamlit component. Add targeted dashboard tests when changing event validation, response normalization or state transitions; retain manual browser checks for rendering and interaction.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Render exits after printing a Python version | Set the Docker Command from the [deployment guide](deployment.md) |
| No listening port or failed dashboard health check | Confirm `0.0.0.0`, Render's `PORT`, and `/_stcore/health` |
| Dashboard loads but analysis cannot connect | Verify a nonempty `API_URL` on Render; check the API from the server environment |
| Invalid API response | Compare the deployed API contract with `services/api_client.py`; verify all expected labels and fields |
| Rate-limited error | HTTP 429; wait before retrying and review API limits |
| Busy error | HTTP 503 with `Retry-After`; inference capacity is occupied |
| Upload rejected | Check image bytes and both dashboard and API restrictions; relevant responses include 400, 413, 415 and 422 |
| Analysis or map timeout | Check API logs and model workload; client timeouts are defined in `api_client.py` |
| One finding has no map | A null map is an allowed unavailable result; inspect the API response before treating this as a viewer fault |
| Missing sample, font or icon | Check the component's relative assets and Docker build context |
| Startup cover stays visible | Use Show application, then inspect component loading, identity and readiness messaging |
| Build fails at the startup patch | Verify the pinned Streamlit version and review the internal-template integration |
| State disappears after refresh or deploy | Session and component state are not durable storage |

For a failure report, include the service, deployed commit, approximate timestamp, action, HTTP status and displayed error. Avoid logging upload bytes, Base64 images or private study details.

## Upgrade checks

Review the startup patch whenever Streamlit changes. Recheck the iframe identity, readiness message, parent-page styling and the full release checklist. The viewer's JavaScript and CSS are part of the Streamlit application even though they run in the browser.

Investigate initial service startup, viewer asset loading, upload transfer and API inference separately. A loading spinner is not evidence of a particular hosting delay.
