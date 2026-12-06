[English](user-workflow.md) | [한국어](user-workflow.ko.md)

# Dashboard user workflow

## Load an image

Choose the sample or upload one PNG/JPEG (up to 10 MB) or DICOM file (up to 17 MB), at most 8,192 pixels per side and 16 megapixels. Images larger than 2,048 pixels are shown as a reduced preview; analysis and the report use the full image. A DICOM file is de-identified and converted to PNG in the dashboard; the converted image is used for the preview, prediction, Grad-CAM and report, and the original file name is replaced with a neutral one. Loading an image does not automatically request prediction. To try a DICOM file, upload `samples/sample-xray.dcm`, a synthetic sample with fake patient details.

Empty, unsupported, oversized, multiple or unreadable uploads produce an upload error. Replacing a loaded study opens a confirmation dialog. Cancel keeps the current study. A successful replacement resets the prediction, selected finding, cached maps, reviewer assessment and optional study details.

## Analyze and inspect

Select **Analyze image**. The dashboard sends the original image bytes to `/predict`, then shows the 14 finding scores and the API's threshold decisions when thresholds were applied. A Top-1 result alone is not a positive threshold detection.

The **Cutoffs** card switches between three operating points: **High sensitivity** (90% sensitivity), **Balanced** (Youden's J, the default) and **High specificity** (90% specificity). Switching changes the cutoffs and recomputes the flags from the same scores, without a new request; the choice carries over to the next image in the session, and the PDF report names it. The card hides the switch when the API sends no operating points.

The dashboard calls `/predict` without the Top-1 overlay (`include_heatmap=false`) and then requests the Grad-CAM map for the Top-1 finding, the highest score, whether or not it is flagged.

Select a finding to request its Grad-CAM overlay. The dashboard caches maps for the current study, including a response indicating that no map is available. Use the viewer's comparison and image controls to inspect the image and overlay. A Grad-CAM visualization is an explanation aid, not a clinical diagnosis.

## Patient details and report

**Add patient details** opens an optional form for age, sex, projection and study date. The study date defaults to today; future dates are rejected. Details and the reviewer assessment belong to the current browser view and do not change the model's prediction.

**Export report** builds a PDF on the dashboard server: a summary page with all scores, cutoffs, patient details and the assessment, then one page per chosen finding with the original image and its Grad-CAM. It uses the cached maps and fetches any missing ones. Viewer adjustments (zoom, brightness, invert, overlay opacity) are not applied. The report is marked as an educational prototype, not for clinical diagnosis.

Reports and study state are not stored. Download the PDF before replacing the image or leaving the session.

## Language and theme

The viewer supports English and Korean and its own light/dark appearance. These controls affect presentation, not the model inputs or disease label contract.

## Service errors

Rate limits, busy inference capacity, invalid images, connection failures and timeouts have distinct error states. A prediction failure retains the image but clears results. A map failure retains prediction scores but clears the overlay. An invalid replacement upload keeps the current study. Wait before manually retrying a rate-limited or busy request. Repeated retries are not queued by the dashboard. See [testing and operations](testing-and-operations.md) for troubleshooting.
