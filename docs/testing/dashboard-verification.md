[English](dashboard-verification.md) | [한국어](dashboard-verification.ko.md)

# Dashboard verification (issue #72)

Checked on 2026-12-04 in headless Chromium against the local API with the deployed ensemble (`2026_11_23_ensemble`). Failure cases used a small fake API that can return errors, slow answers, no cutoffs or no heatmaps. All images were synthetic or the bundled sample; no patient data.

Result: every check below passed in both English and Korean.

## Languages and layout

| Check | Result |
| --- | --- |
| Every label, finding name, legend, status and error has a Korean text | Pass. Korean mode shows only product names in Latin letters (VisionX, Grad-CAM, DICOM, PDF). |
| Switching language keeps the image, results, selected finding, patient details and assessment | Pass |
| Language and theme are kept after a page reload | Pass |
| No sideways scrolling and no cut-off text | Pass at 390 px (phone), 1180 px (tablet) and 1440 px (desktop), light and dark |
| Windows (report, patient details, model info, replace image) open fully on screen | Pass, including on a 390 px phone screen |
| One Korean word for "cutoff": 기준값 | Pass (before, the dashboard mixed 기준값 and 임계값) |

## Uploads

| Check | Result |
| --- | --- |
| Text file, empty file, file over the limit, broken PNG | Clear error, current study kept |
| Broken DICOM, CT DICOM, DICOM marked with printed patient details | Clear error with the reason |
| Choosing a new image while analysis is running | Ignored; replace, sample and display modes are locked |
| Cancel a replacement | Results, patient details and assessment kept |
| Confirm a replacement | Results, patient details and assessment cleared |
| "Loading image" cover | Closes after every good and bad upload |

## Analysis and service errors

| Check | Result |
| --- | --- |
| API offline | "Could not reach the analysis service", image kept |
| API takes longer than 60 seconds | Timeout message after 60 s, image kept, retry works without uploading again |
| API returns an error, then retry | Retry works |
| Five fast clicks on Analyze | One request reaches the API |

## Results and Grad-CAM

| Check | Result |
| --- | --- |
| No finding meets its cutoff | "No findings met their cutoff." |
| API sends no cutoffs | "Scores available. Cutoffs were not applied." Status shows Not evaluated |
| Low score that meets its own cutoff | Flagged (Consolidation 0.13 with cutoff 0.06 on the sample image) |
| Empty heatmap | Original image stays visible with a message |
| Heatmap request fails | Original image stays visible, Grad-CAM can be retried |
| Clicking three findings quickly | The heading, the highlighted row and the heatmap all show the last finding |

## Not checked

- Real hospital DICOM files. The DICOM checks used files made from the sample image.
- Screen readers. Buttons and sliders have labels, but no screen reader was used.
- Browsers other than Chromium.
