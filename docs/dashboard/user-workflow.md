# Dashboard user workflow

## Load an image

Choose the sample or upload one PNG/JPEG within the limit shown by the viewer. The sample loads into the same workflow as an uploaded image. Loading an image does not automatically request prediction.

Empty, unsupported, oversized, multiple or unreadable uploads produce an upload error. Replacing a loaded study opens a confirmation dialog. Cancel keeps the current study. A successful replacement resets the prediction, selected finding, cached maps, reviewer assessment and optional study details.

## Analyze and inspect

Select **Analyze image**. The dashboard sends the original image bytes to `/predict`, then shows the 14 finding scores and the API's threshold decisions when thresholds were applied. A Top-1 result alone is not a positive threshold detection.

The prediction request already computes a Top-1 overlay, but the dashboard does not display that returned image. When threshold detections exist, it automatically requests a separate map for the highest-scoring detected finding. Otherwise it waits for a finding or heatmap-mode selection.

Select a finding to request its Grad-CAM overlay. The dashboard caches maps for the current study, including a response indicating that no map is available. Use the viewer's comparison and image controls to inspect the image and overlay. A Grad-CAM visualization is an explanation aid, not a clinical diagnosis.

## Review and print

Optional study details and reviewer assessment belong to the current browser view. They do not change the model's prediction. **Export report** opens the browser print dialog; choose a printer or the browser's save-to-PDF option. Export is unavailable while the selected map is loading.

Review the print preview before saving. Reports and study state are not stored in a dashboard database. Export anything needed before replacing the image or leaving the session.

## Language and theme

The viewer supports English and Korean and its own light/dark appearance. These controls affect presentation, not the model inputs or disease label contract.

## Service errors

Rate limits, busy inference capacity, invalid images, connection failures and timeouts have distinct error states. A prediction failure retains the image but clears results. A map failure retains prediction scores but clears the overlay. An invalid replacement upload keeps the current study. Wait before manually retrying a rate-limited or busy request. Repeated retries are not queued by the dashboard. See [testing and operations](testing-and-operations.md) for troubleshooting.
