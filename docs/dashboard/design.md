[English](design.md) | [한국어](design.ko.md)

# Dashboard redesign and design decisions

This page explains how the VisionX dashboard changed in the redesign (#64, #77) and the follow-up work (#82, #89, #98, #117), and why it looks and behaves the way it does. It covers the screens, the visual language and the decisions behind them. For how the dashboard is built, see [Architecture](architecture.md). For step-by-step use, see [User workflow](user-workflow.md).

Screenshots were taken from the live dashboard (<https://visionx-viewer.onrender.com/>) on 2026-12-05 at 1440 × 900 with the bundled sample image (`sample-xray.png`) and the synthetic DICOM sample (`samples/sample-xray.dcm`). The scores in them are real model output for that sample.

VisionX is an educational prototype. Nothing on these screens is a diagnosis.

## 1. Before the redesign

The first dashboard (October and November 2026) was built from standard Streamlit widgets:

- Two columns: the image on the left and the results on the right, with an "Image focus" layout that put the results below a wider image.
- Original image and Grad-CAM shown side by side as static pictures, chosen with a radio button. No zoom, pan or overlay control.
- Grad-CAM for the Top-1 finding only.
- Scores as a bar chart and a "Findings summary". The API had no cutoffs yet, so `detected_diseases` was always empty and nothing was flagged.
- Model details hidden in an expander. A preview toggle showed illustrative scores without the API.

Main problems found when we reviewed it:

| Problem | Effect |
| --- | --- |
| No per-finding cutoffs in the interface | A user could not tell which scores matter; the highest score looked like a diagnosis |
| One heatmap, no way to pick a finding | The explanation did not match the finding the user was reading about |
| Widget layout scrolled as one long page | Image, scores and explanation were not visible at the same time |
| Static images | No zoom, no way to compare the overlay with the original at the same position |
| No onboarding | A first-time user did not know what to upload or what happens next |
| English-centred, light only | The course and our reviewers need Korean; long reading sessions are easier in a dark theme |

## 2. Goals of the redesign

1. **Everything for one study on one screen**: image information, the image itself and all 14 findings, without page scrolling at 1440 × 900 and on smaller laptop screens down to 1366 × 657 (#167).
2. **Scores, cutoffs and flags that cannot be misread**: show what the model output is and what it is not.
3. **An explanation for every finding**, not only the Top-1.
4. **A guided first visit**: upload, analyze, review.
5. **English and Korean, light and dark**, with the same layout in all four combinations.
6. **Safe by default**: no patient names or IDs, a visible "not for clinical diagnosis" notice, and human review kept separate from AI output.

The design was made first as a canvas of 11 screens per theme and language (**VisionX Viewer and PDF report**, <https://claude.ai/artifact/KM2zf3uLh71EFwjN22gnk4>), then implemented as one custom Streamlit component (HTML, CSS and JavaScript in `src/dashboard/components/viewer/`).

## 3. Layout

Three columns, following the layout of clinical CXR viewers (study information on the left, image in the middle, AI panel on the right):

| Column | Contents | Why |
| --- | --- | --- |
| Left | Image card (file, format, size, optional patient details), cutoffs note, flagged findings, display and heatmap controls | Context and controls that change rarely |
| Middle | Image viewer with Original / Grad-CAM / Split, zoom, invert, fit and reset | The image gets the most space |
| Right | AI findings table, reading guide (ⓘ), reviewer assessment, report export | Results are read top to bottom next to the image |

A header carries the actions that apply to the whole study (upload or replace, theme, language, model info), and every screen ends with the footer **"Educational prototype · Not for clinical diagnosis"**.

### Fitting the window (#167)

The viewer shows all 14 findings, the reviewer assessment and the export button without scrolling on common laptop screens, from 1366 × 657 upwards.

- **Reading guide in a popover.** The score bands, the cutoff tick and the flag are explained in a box that opens from the ⓘ button next to "AI findings". It closes with Esc, a click outside, or the same button. The findings table uses the space that the always-visible legend used to take.
- **Compact layout for short windows.** When the window is at least 1101 px wide and less than 1000 px high, padding, gaps and row heights are reduced. Taller windows keep the normal layout.
- **Narrow desktop (1101 to 1249 px).** The findings column is at least 300 px wide and the score bar is narrower, so finding names do not wrap onto two lines.
- **Lower minimum height.** The dashboard needs at least 640 px of height (it was 820 px), so a window 657 px high no longer scrolls as a whole page.
- **Scroll hints.** Where the left column or the findings list still scrolls (for example the explanation line under the heatmap sliders at 1366 × 657), a soft fade shows which edge has more content and a thin scrollbar stays visible. If findings are hidden below, a button reads "▾ N more findings below" and scrolls the list to the end.

## 4. Screens

### Before upload

![Before upload](assets/design/01-before-upload.jpg)

The empty state explains the three steps (Upload → Analyze → Review), lists the accepted formats and limits, and offers two samples: **Try PNG sample** and **Try DICOM sample**. The AI panel says where results will appear and its ⓘ button already opens the legend (the reading guide), so the user learns how to read results before seeing any.

### Image ready (PNG/JPEG and DICOM)

![PNG ready](assets/design/02-png-ready.jpg)

Loading an image does **not** start analysis. The user sees the image first and starts the analysis on purpose with **Analyze image**. This avoids sending a wrong file to the model and makes the AI step an explicit action.

![DICOM ready](assets/design/04-dicom-ready.jpg)

A DICOM file is de-identified and converted to PNG in the dashboard. Its name is replaced with "DICOM X-ray", so no patient name or ID from the header reaches the screen, the API or the report.

### Optional patient details

![Patient details](assets/design/03-patient-details.jpg)

Age, sex, projection and study date are optional and only used in the report. The study date defaults to today and future dates are rejected (a suggestion from the mentor review). There is deliberately no name or ID field.

### Analyzing

![Analyzing](assets/design/05-analyzing.jpg)

A loading state with a clear message, and the Analyze button cannot be pressed twice. On the live service the findings appear about 3.5 seconds after the click; the server-side prediction itself takes about 0.4 seconds (measured 2026-12-05).

### Results

![Results](assets/design/06-results.jpg)

- **AI findings table**: Finding, a 0–1 scale bar, Score and Cutoff for all 14 findings, sorted by score. The badge shows "4 of 14 flagged".
- **Flagged findings** in the left column repeat only the findings that reached their cutoff, as shortcuts.
- The highest-scoring finding is selected by default, and its Grad-CAM loads.
- **Reviewer assessment** (Normal / Abnormal, "Not reviewed" by default) is human input and is kept visually separate from the AI output.

### Grad-CAM and Split

![Grad-CAM](assets/design/07-gradcam.jpg)

Selecting any finding, in the table or in the flagged list, shows its Grad-CAM. The viewer title names the finding ("Grad-CAM · Effusion"), a colour scale explains "Lower influence → Higher influence", and the heatmap controls (brightness, contrast, opacity) change only the display, never the result. The heatmap is the average of the five DenseNet-121 folds of the ensemble; the viewer, the PDF and the API documentation say so.

![Split](assets/design/08-split.jpg)

**Split** shows the original and the overlay side by side, with the same zoom and position, so the highlighted area can be checked against the anatomy.

### Korean and dark theme

![Korean, dark theme](assets/design/09-korean-dark.jpg)

Every label, message, tooltip and the PDF exist in English and Korean. Medical terms follow the Korean translation style guide (`docs/translation-style-guide.md`). The dark theme keeps the same layout and contrast rules; only colour tokens change.

### Replace image and errors

![Replace dialog](assets/design/10-replace-dialog.jpg)

Replacing an image asks for confirmation and says what will be cleared. After a replacement, the previous results, selected finding, heatmaps, patient details and assessment are all cleared, so results from one image can never appear next to another. Invalid, oversized or unreadable files, rate limits, a busy server and timeouts each have their own message, and a failed analysis can be retried without uploading again.

### PDF report

![Report dialog](assets/design/11-report-dialog.jpg)

The user chooses what the report contains: summary only, summary plus flagged findings, or all findings.

| Summary page | Finding page |
| --- | --- |
| ![PDF summary](assets/design/12-pdf-summary.jpg) | ![PDF finding page](assets/design/13-pdf-finding.jpg) |

The report is always light, A4, and repeats the educational-prototype notice on every page. It prints the model version, the analysis time, optional patient details and the reviewer assessment, but never a name or ID.

## 5. How results are communicated

These are the decisions we discussed most, because they decide whether a user misreads the model.

**Colour and flag mean two different things.**

| Signal | Meaning | Rule |
| --- | --- | --- |
| Bar colour | Score band only | Green < 0.3, amber 0.3 to < 0.5, red ≥ 0.5 |
| Black tick on the bar | That finding's cutoff | One cutoff per finding for the chosen operating point (Youden J by default), chosen on out-of-fold training predictions |
| ⚑ Flag | The score reached that finding's cutoff | `score >= cutoff` |

Cutoffs differ a lot between findings (in the deployed model from 0.0013 for Hernia to 0.3533 for Infiltration), so a green, low score can still be flagged (in the screenshot, Mass 0.19 with cutoff 0.09) and an amber score can be below its cutoff. The legend says this in one sentence: "Colors show score bands. Flags use each finding's cutoff."

**No "Below threshold" text on every row.** Thirteen rows of "Below threshold" drew more attention than the one flag that matters. The legend explains that no flag means below the cutoff. The PDF, which is read without the legend in view, does print the status on each row.

**Cutoffs are presets, not sliders.** The cutoffs come from the model bundle and were chosen on training data. Letting users move them freely would change the meaning of a flag without changing its look. Instead, the Cutoffs card offers the three operating points the evaluation measured: High sensitivity (90% sensitivity), Balanced (Youden's J, the default) and High specificity (90% specificity). They are named after what they hold constant, as CAD products with selectable modes (high-sensitivity, high-specificity) and FDA submissions (a "default balanced" operating point) name them. Use-based names were rejected: "Confirmation" (확진) would suggest the AI confirms a diagnosis. The badge and a one-line note always say which one is active, and the PDF report names it. Youden's J alone flagged 3.5 of 14 findings per image on the test set, mostly false alarms for rare findings, which is why the stricter point is one click away.

**A flag is not a diagnosis.** The words "diagnosis", "positive" and "normal" are not used for AI output. "Normal / Abnormal" exists only as the human reviewer's assessment, labelled "Human input".

**Small scores keep two significant digits on screen.** Scores and cutoffs of 0.1 and above show two decimals (0.31); below 0.1 they show two significant digits (0.047, 0.0013), and below 0.001 they show "<0.001". With two decimals everywhere, rare findings read "0.00 / 0.00" (Hernia's cutoff is 0.0013), which hid whether a score was above or below its cutoff. The comparison always uses the unrounded value. The viewer and the PDF report use the same rule (`formatScore` in `viewer.js`, `score_text` in `services/report.py`).

## 6. Visual language

Colour tokens (implemented in `src/dashboard/components/viewer/viewer.css`):

| Token | Light | Dark |
| --- | --- | --- |
| Page | `#B3BFD5 → #D3DAE7 36% → #E8ECF2` | `#0A0D13 → #10151F 55% → #141A26` |
| Card | `#F7F8FA` | `#171C27` |
| Line | `#DDE2EA` | `#2B3446` |
| Ink | `#14161B` | `#EEF1F7` |
| Muted | `#525B69` | `#9FAABD` |
| Selected row | `#E6EBFB` | `#222C4B` |
| Flag / warning | `#E0743F` | `#F28A57` |
| Image card | `#DCE3FA` | `#1F2845` |

Score bands: `#1F9D57`, `#E8A400`, `#DC3B30`. Fonts: Manrope and Outfit for Latin text, Noto Sans KR for Korean.

Other rules:

- In the light theme the viewer panel is light too; only the X-ray area is black, as X-rays are read on black.
- Rounded cards and pill buttons for a calm, non-alarming look; orange is reserved for flags and warnings.
- No gradient on the image card, no search bar: there is one study at a time, so search would suggest a patient database that does not exist.

## 7. Implemented and planned

| Feature | Status |
| --- | --- |
| Three-column viewer, light/dark, English/Korean | Implemented (#77) |
| Scores, cutoffs, flags, legend, reviewer assessment | Implemented (#68, #77) |
| Fit to window: reading-guide popover, compact layout for short windows, scroll hints | Implemented (#167) |
| Grad-CAM for every finding, Original / Grad-CAM / Split, opacity | Implemented (#77); five-fold average (#117) |
| Zoom, pan, invert, fit, reset | Implemented (#89) |
| Loading feedback, retry, replace confirmation, error states | Implemented (#82, #77) |
| DICOM upload with de-identification, DICOM sample | Implemented (#89, #117) |
| Optional patient details, study date defaults to today | Implemented (#89) |
| PDF report: summary, flagged or all findings | Implemented (#89) |
| Faster first results (`include_heatmap=false`, one Grad-CAM request) | Implemented (#98) |
| Showing de-identified DICOM header values (age, sex, view, study date) on the image card | Planned. The canvas shows them; the dashboard currently drops the header and asks for these details in the optional form |
| Marker and Measure tools | Planned, not implemented |
| A multi-patient overview ("control room" dashboard) | Out of scope for this prototype |

Known layout limits: on smaller screens the left column scrolls when it has many items; the mentor noted this needs no change (review of 2026-12-05). Since #167 the column shows a fade and a scrollbar when it scrolls, and the findings table fits from 1366 × 657 upwards, so the last row (Hernia) no longer scrolls out of sight. At 1366 × 657 in the Grad-CAM view, the explanation line under the opacity slider still needs a scroll.

## 8. Related documents

- [User workflow](user-workflow.md): how to use each screen
- [Architecture](architecture.md): component, events and state
- [Testing and operations](testing-and-operations.md): manual checks
- Model performance report (#67): what the scores and cutoffs mean in numbers
