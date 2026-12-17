const byId = id => document.getElementById(id);
// Reload the full Streamlit page using its current deployment URL.
byId("home").href =
  new URLSearchParams(window.location.search).get("streamlitUrl")
  || document.referrer
  || "/";
// The viewer runs in Streamlit's sandboxed iframe, which may not navigate the main page.
// Reset the study inside the app instead.
byId("home").onclick = event => {
  event.preventDefault();
  emit({ kind: "reset" });
};
const page = document.querySelector(".page");
const picker = byId("file");
const drop = byId("drop");
const replaceDialog = byId("replace-dialog");
const exportButton = byId("export-report");
let locale = "en";
let parentOrigin = document.referrer ? new URL(document.referrer).origin : "*";
let messageKey = "startNote";
let filename = "";
let revision = 0;
let maxBytes = 0;
let maxDicomBytes = 0;
let savedReportId = null;
let view = { phase: "empty" };
let fileError = "";
let pendingSample = null;
let pendingUpload = null;
function send(type, fields = {}) {
  window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:" + type, ...fields }, parentOrigin);
}

function updateMessage(key, name = "") {
  messageKey = key;
  filename = name;
  byId("message").textContent = copy[locale][key] + (name ? " · " + name : "");
}

function translate() {
  document.documentElement.lang = locale;
  document.title = t("pageTitle");
  document.querySelectorAll("[data-i18n]").forEach(node => {
    node.textContent = t(node.dataset.i18n);
  });
  for (const [key, attr] of Object.entries({
    "data-i18n-aria": "aria-label",
    "data-i18n-title": "title",
    "data-i18n-alt": "alt",
    "data-i18n-placeholder": "placeholder",
  })) {
    document.querySelectorAll(`[${key}]`).forEach(node => {
      node.setAttribute(attr, t(node.getAttribute(key)));
    });
  }
  updateMessage(messageKey, filename);
  showFileError(fileError);
}

function emit(value) {
  const id = crypto.randomUUID?.() ?? Date.now() + "-" + Math.random();
  send("setComponentValue", { dataType: "json", value: { ...value, id } });
  return id;
}

function rejectUpload(reason, file) {
  if (replaceDialog.open) replaceDialog.close();
  emit({
    kind: "reject_upload",
    reason,
    name: file?.name ?? "",
    size: file?.size ?? null,
  });
}

function selectFile(file) {
  if (pendingUpload) return;
  // A new image must not replace the study while the service is still working on it.
  if (view.phase === "analyzing" || view.map_status === "loading"
    || view.report?.status === "building") return;
  if (!file) return;
  const ticket = ++revision;
  // Invalid candidates go directly to the existing upload-error card.
  const limit = /\.(dcm|dicom)$/i.test(file.name) ? maxDicomBytes : maxBytes;
  if (file.size > limit) return rejectUpload("too_large", file);
  if (!file.size) return rejectUpload("empty", file);
  if (!/\.(png|jpe?g|dcm|dicom)$/i.test(file.name)) {
    return rejectUpload("unsupported", file);
  }
  const candidate = { file, ticket, imageId: view.image_id };
  // First upload goes straight to the viewer.
  if (!view.image_id) {
    void sendSelectedFile(candidate);
    return;
  }
  openReplacement(candidate);
}

async function sendSelectedFile({ file, ticket, imageId }) {
  if (pendingUpload) return;
  const loading = byId("upload-loading");
  const request = { id: null };
  pendingUpload = request;
  loading.hidden = false;
  paint();
  try {
    const encoded = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
    if (ticket !== revision || imageId !== view.image_id) {
      if (pendingUpload === request) {
        pendingUpload = null;
        loading.hidden = true;
        paint();
      }
      return;
    }
    request.id = emit({ kind: "upload", name: file.name, content: encoded });
  } catch {
    if (pendingUpload === request) {
      pendingUpload = null;
      loading.hidden = true;
      paint();
    }
    if (ticket === revision && imageId === view.image_id) {
      rejectUpload("unreadable", file);
    }
  }
}

function openReplacement(candidate = null) {
  pendingReplacement = candidate;
  const newName = candidate?.file.name;
  byId("replace-title").textContent = t("replaceTitle");
  byId("current-file-label").textContent = t("currentImage");
  byId("new-file-label").textContent = t("newImage");
  byId("current-file-name").textContent = view.filename;
  byId("new-file-name").textContent = newName ?? t("chooseImage");
  byId("replace-description").textContent = view.result
    ? t("replaceWithResults")
    : t("replaceWithoutResults");
  byId("export-first").hidden = !view.result;
  byId("export-first").textContent = t("exportFirst");
  byId("cancel-replace").textContent = t("keepCurrent");
  byId("confirm-replace").textContent = candidate
    ? t("replace")
    : t("chooseNewImage");

  if (!replaceDialog.open) showDialog(replaceDialog);
}

// On phones the viewer is much taller than the screen.
// Center the window on the visible part.
function showDialog(dialog) {
  dialog.style.marginTop = "";
  dialog.showModal();

  let visible;

  try {
    const frame = window.frameElement.getBoundingClientRect();
    const top = Math.max(0, -frame.top);

    visible = {
      top,
      height: Math.min(
        frame.height,
        window.parent.innerHeight - frame.top
      ) - top,
    };
  } catch {
    return;
  }

  if (window.innerHeight <= window.parent.innerHeight) return;

  dialog.style.maxHeight = `${window.parent.innerHeight - 32}px`;
  dialog.style.marginTop =
    `${visible.top + Math.max(16, (visible.height - dialog.offsetHeight) / 2)}px`;
}

function startUpload() {
  if (pendingSample) return;
  if (view.image_id) openReplacement();
  else picker.click();
}

const reportDialog = byId("report-dialog");

function exportCurrentReport() {
  if (!view.result || view.map_status === "loading") return;
  if (replaceDialog.open) replaceDialog.close();
  const chosen = new Set(view.result.detected);
  const entries = Object.entries(view.result.scores).sort((a, b) => b[1] - a[1]);
  byId("report-findings").replaceChildren(...entries.map(([name, score]) => {
    const row = document.createElement("label");
    const box = document.createElement("input");
    const title = document.createElement("span");
    const value = document.createElement("span");
    box.type = "checkbox";
    box.value = name;
    box.checked = chosen.has(name);
    box.onchange = paintReport;
    title.dataset.finding = name;
    title.dataset.flag = chosen.has(name) ? " ⚑" : "";
    value.textContent = formatScore(score);
    row.append(box, title, value);
    return row;
  }));
  paintReport();
  showDialog(reportDialog);
}

function chosenFindings() {
  return [...byId("report-findings").querySelectorAll("input:checked")].map(box => box.value);
}

function paintReport() {
  const report = view.report;
  const building = report?.status === "building";
  const count = chosenFindings().length;
  byId("report-title").textContent = both("Create PDF report", "PDF 보고서 만들기");
  byId("report-description").textContent = both(
    "Page 1 is a summary. Choose the findings that should get their own page.",
    "첫 페이지는 요약입니다. 별도 페이지에 넣을 소견을 선택하세요.");
  byId("report-none").textContent = both("Summary only", "요약만");
  byId("report-flagged").textContent = both("Flagged only", "기준값 이상만");
  byId("report-all").textContent = both("All findings", "전체 소견");
  for (const title of byId("report-findings").querySelectorAll("[data-finding]")) {
    title.textContent = label(title.dataset.finding) + title.dataset.flag;
  }
  byId("report-status").textContent = building
    ? report.done < report.total - 1
      ? both(`Preparing heatmap ${report.done + 1} of ${report.total - 1}…`,
        `히트맵 준비 중 ${report.done + 1}/${report.total - 1}…`)
      : both("Writing the PDF…", "PDF 작성 중…")
    : report?.status === "error"
      ? both("The PDF could not be created. Your review is still here. Try again.",
        "PDF를 만들지 못했습니다. 검토 내용은 그대로 있습니다. 다시 시도하세요.")
      : both(`${count + 1} page${count ? "s" : ""}`, `총 ${count + 1}페이지`);
  byId("report-progress").hidden = !building;
  if (building) {
    byId("report-progress").max = report.total;
    byId("report-progress").value = report.done;
  }
  byId("cancel-report").textContent = both("Close", "닫기");
  byId("create-report").textContent = report?.status === "error"
    ? both("Try again", "다시 시도") : both("Download PDF", "PDF 다운로드");
  for (const control of reportDialog.querySelectorAll("input, button")) control.disabled = building;
}

function choose(test) {
  for (const box of byId("report-findings").querySelectorAll("input")) box.checked = test(box.value);
  paintReport();
}

byId("report-none").onclick = () => choose(() => false);
byId("report-flagged").onclick = () => choose(name => view.result.detected.includes(name));
byId("report-all").onclick = () => choose(() => true);
byId("cancel-report").onclick = () => reportDialog.close();
// Escape must not hide a report that is still being written.
reportDialog.addEventListener("cancel", event => {
  if (view.report?.status === "building") event.preventDefault();
});
byId("create-report").onclick = () => {
  for (const control of reportDialog.querySelectorAll("input, button")) control.disabled = true;
  emit({
    kind: "create_report",
    image_id: view.image_id,
    locale,
    findings: chosenFindings(),
    patient,
    assessment,
    utc_offset_minutes: -new Date().getTimezoneOffset(),
  });
};

function saveFinishedReport() {
  const report = view.report;
  if (report?.status !== "ready" || report.id === savedReportId) return;
  savedReportId = report.id;
  const bytes = Uint8Array.from(atob(report.data), char => char.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = report.name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  if (reportDialog.open) reportDialog.close();
  emit({ kind: "close_report" });
}
byId("upload").onclick = startUpload;
byId("choose").onclick = startUpload;
byId("cancel-replace").onclick = () => replaceDialog.close();
replaceDialog.addEventListener("close", () => {
  if (!replaceDialog.open) pendingReplacement = null;
});
byId("confirm-replace").onclick = () => {
  const candidate = pendingReplacement;
  if (!candidate) {
    picker.click();
    return;
  }
  replaceDialog.close();
  if (candidate.imageId === view.image_id) void sendSelectedFile(candidate);
};
byId("export-first").onclick = exportCurrentReport;
exportButton.onclick = exportCurrentReport;
picker.onchange = () => {
  if (picker.files.length) selectFile(picker.files[0]);
  picker.value = "";
};
drop.ondragover = event => { event.preventDefault(); drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = event => {
  event.preventDefault();
  drop.classList.remove("over");
  const files = event.dataTransfer.files;
  if (files.length !== 1) {
    revision++;
    rejectUpload("multiple");
    return;
  }
  selectFile(files[0]);
};
// The onboarding drop zone is hidden once a study is loaded.
const loadedViewer = byId("loaded");
loadedViewer.ondragover = event => event.preventDefault();
loadedViewer.ondrop = event => {
  event.preventDefault();
  if (!byId("upload").disabled) drop.ondrop(event);
};
// Browsers cannot display DICOM, but the sample DICOM was made from the PNG sample and
// Streamlit converts it back to the same pixels (tests/dashboard/test_images.py checks this).
// Both samples therefore preview the preloaded PNG, under the name Streamlit will give them.
const SAMPLE_NAMES = { png: "sample-xray.png", dicom: "DICOM X-ray" };
function chooseSample(variant) {
  if (pendingSample || pendingUpload) return;
  revision++;
  const request = { previousImageId: view.image_id };
  pendingSample = request;
  updateMessage("sampleSelected");
  // Show the decoded image in this browser before waiting for Streamlit.
  if (preloadedSample) showSamplePreview(request, variant);
  else {
    paint();
    preloadSample().then(() => showSamplePreview(request, variant));
  }
  emit(variant === "dicom" ? { kind: "sample", variant } : { kind: "sample" });
}
byId("sample").onclick = () => chooseSample("png");
byId("sample-dicom").onclick = () => chooseSample("dicom");
function showSamplePreview(request, variant) {
  // A server response may have arrived while the preload was still running.
  if (pendingSample !== request || !preloadedSample) return;
  view = {
    phase: "registering",
    filename: SAMPLE_NAMES[variant],
    image_url: preloadedSample.src,
    width: preloadedSample.naturalWidth,
    height: preloadedSample.naturalHeight,
    result: null,
    selected: null,
    map_status: "idle",
    overlay: null,
  };
  paint();
}
// Language and theme survive a page reload. Storage can be blocked in private windows.
function remember(key, value) {
  try { localStorage.setItem("visionx-" + key, value); } catch { /* keep for this visit only */ }
}
function recall(key) {
  try { return localStorage.getItem("visionx-" + key); } catch { return null; }
}
function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  one(".theme").setAttribute("aria-pressed", String(dark));
}
byId("language").onclick = () => {
  locale = locale === "en" ? "ko" : "en";
  remember("language", locale);
  translate();
  paint();
};
document.querySelector(".theme").onclick = () => {
  const dark = !document.documentElement.classList.contains("dark");
  setTheme(dark);
  remember("theme", dark ? "dark" : "light");
};
// Dropping a file outside the viewer must not navigate away from the dashboard.
window.addEventListener("dragover", event => event.preventDefault());
window.addEventListener("drop", event => event.preventDefault());
byId("info").onclick = () => showDialog(byId("model-info-dialog"));
window.addEventListener("message", event => {
  if (event.source !== window.parent || event.data?.type !== "streamlit:render") return;
  parentOrigin = event.origin;
  const args = event.data.args;
  if (!args?.view) return;
  maxBytes = args.max_bytes;
  maxDicomBytes = args.max_dicom_bytes;
  if (pendingSample) {
    const registered = args.view.image_id
      && args.view.image_id !== pendingSample.previousImageId;
    const failed = Boolean(args.view.upload_problem);
    // Streamlit first sends the old state while handling the sample event.
    // Keep the local preview until it returns the registered study or an error.
    if (!registered && !failed) return;
    pendingSample = null;
  }
    view = args.view;
  showFileError(view.phase === "invalid_image" ? "invalidImage" : "");
  paint();
  saveFinishedReport();

  if (pendingUpload && args.view.upload_event_id === pendingUpload.id) {
    const request = pendingUpload;
    if (view.upload_problem || !view.image_url) {
      pendingUpload = null;
      byId("upload-loading").hidden = true;
      paint();
    } else {
      // Wait for the browser to decode the returned image.
      const image = byId("xray");
      const finishUpload = () => {
        if (pendingUpload !== request) return;
        pendingUpload = null;
        byId("upload-loading").hidden = true;
        paint();
      };
      if (image.complete && image.naturalWidth > 0) {
        finishUpload();
      } else {
        image.addEventListener("load", finishUpload, { once: true });
        image.addEventListener("error", () => {
          if (pendingUpload !== request) return;
          pendingUpload = null;
          byId("upload-loading").hidden = true;
          showFileError("invalidImage");
          paint();
        }, { once: true });
      }
    }
  }
  window.visionXStartup?.markReady();
});
if (recall("language") === "ko") locale = "ko";
translate();
send("componentReady", { apiVersion: 1 });
function resizeFrame() { send("setFrameHeight", { height: Math.ceil(page.getBoundingClientRect().height) }); }
new ResizeObserver(resizeFrame).observe(page);
resizeFrame();
function showFileError(key) {
  fileError = key;
  const notice = byId("file-error");
  notice.hidden = !key;
  notice.textContent = key ? copy[locale][key] : "";
}

function label(name) {
  const english = name.replaceAll("_", " ");
  return locale === "ko" ? (findingNamesKo[name] ?? english) : english;
}
const one = selector => document.querySelector(selector);
const both = (en, ko) => locale === "ko" ? ko : en;

function t(key, params = {}) {
  const text = copy[locale][key] ?? copy.en[key];

  if (text === undefined) {
    console.warn(`Missing translation: ${key}`);
    return key;
  }

  return text.replace(/\{(\w+)\}/g, (match, name) =>
    Object.hasOwn(params, name) ? String(params[name]) : match
  );
}

setTheme(recall("theme") === "dark");
const modes = [...document.querySelectorAll(".modes button")];
// Operating points. The API sends every point's cutoffs with the scores; choosing one asks
// Streamlit to recompute the flags, without a new request to the API.
const DEFAULT_POINT = "youden_j";
const pointButtons = [...document.querySelectorAll(".operating-points button")];
pointButtons.forEach(button => {
  button.onclick = () => {
    const point = button.dataset.point;
    if (!view.result || point === view.result.operating_point) return;
    emit({ kind: "operating_point", image_id: view.image_id, point });
  };
});
const tools = [...document.querySelectorAll(".tools button")];
let imageId;
let lastSelection;
let mode = "original";
let assessment = "";
let zoom = 1;
let drag = null;
let inverted = false;
let splitPercent = 50;
const splitDivider = byId("split-divider");
const patientDialog = byId("patient-dialog");
let patient = { age: "", sex: "", projection: "", studyDate: "" };
let pendingReplacement = null;

// Today's date in the browser's time zone, formatted for <input type="date">.
// toISOString() alone would give the UTC date, which is yesterday in Korea before 09:00.
function todayLocal() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
}

function sexLabel(value) {
  return {
    female: t("female"),
    male: t("male"),
    other: t("other"),
  }[value] ?? "";
}

function paintPatientDetails() {
  const hasImage = Boolean(view.image_id);
  const age = patient.age === ""
    ? ""
    : t("ageValue", { age: patient.age });
  const details = [
    [t("age"), age],
    [t("sex"), sexLabel(patient.sex)],
    [t("view"), patient.projection],
    [t("studyDate"), patient.studyDate],
  ].filter(([, value]) => Boolean(value));
  const hasDetails = hasImage && details.length > 0;
  const summary = byId("patient-summary");
  summary.hidden = !hasDetails;
  byId("patient-card-title").textContent = t("patientCaps");
  byId("patient-source").textContent = t("patientSource");
  byId("study-date-label").textContent = t("studyDate");
  const facts = byId("patient-facts");
  facts.replaceChildren();
  for (const [label, value] of details) {
    const field = document.createElement("div");
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = label;
    description.textContent = value;
    field.append(term, description);
    facts.append(field);
  }
  document.querySelector(".image-card").classList.toggle("compact-file", hasDetails);
  const edit = byId("patient-details");
  edit.hidden = !hasImage;
  edit.disabled = view.phase === "analyzing" || view.map_status === "loading";
  edit.textContent = hasDetails
    ? t("editPatientDetails")
    : t("addPatientDetails");
  byId("patient-title").textContent =
    t("patientDetailsTitle");
  byId("patient-description").textContent = t("patientDescription");
  byId("age-label").textContent = t("age");
  byId("sex-label").textContent = t("sex");
  byId("projection-label").textContent = t("xrayView");
  for (const option of byId("patient-sex").options) {
    option.textContent = option.value ? sexLabel(option.value) : "—";
  }
  byId("skip-details").textContent = details.length
    ? t("cancel")
    : t("skip");
  byId("save-details").textContent = details.length
    ? t("saveChanges")
    : t("addDetails");
}
byId("patient-details").onclick = () => {
  if (!view.image_id) return;
  // Each opening starts from the last saved values.
  byId("patient-age").value = patient.age;
  byId("patient-sex").value = patient.sex;
  byId("patient-view").value = patient.projection;
  byId("patient-study-date").max = todayLocal();
  byId("patient-study-date").value = patient.studyDate || todayLocal();
  showDialog(patientDialog);
};
byId("skip-details").onclick = () => patientDialog.close();
byId("patient-form").onsubmit = event => {
  event.preventDefault();
  patient = {
    age: byId("patient-age").value,
    sex: byId("patient-sex").value,
    projection: byId("patient-view").value,
    studyDate: byId("patient-study-date").value,
  };
  patientDialog.close();
  paintPatientDetails();
};
one(".sliders").innerHTML = `
  <label><span id="brightness-name"></span><output id="brightness-value">0</output>
    <input id="brightness" type="range" min="-80" max="100" value="0"></label>
  <label><span id="contrast-name"></span><output id="contrast-value">0</output>
    <input id="contrast" type="range" min="-80" max="100" value="0"></label>
  <label id="opacity-row" hidden><span id="opacity-name"></span>
    <output id="opacity-value">45%</output>
    <input id="opacity" type="range" min="0" max="100" value="45"></label>`;

function resetDisplay() {
  zoom = 1;
  splitPercent = 50;
  inverted = false;
  byId("brightness").value = "0";
  byId("contrast").value = "0";
  byId("opacity").value = "45";
  byId("viewport").scrollTo(0, 0);
}

function updateSplit() {
  const overlay = byId("overlay");
  const active = mode === "split" && Boolean(view.overlay);
  splitDivider.hidden = !active;
  overlay.style.clipPath = active ? `inset(0 0 0 ${splitPercent}%)` : "";
  if (!active) return;
  splitDivider.style.left = `${splitPercent}%`;
  const percent = Math.round(splitPercent);
  splitDivider.setAttribute("aria-valuenow", String(percent));
  splitDivider.setAttribute(
    "aria-label",
    t("originalRevealed")
  );
  splitDivider.setAttribute(
    "aria-valuetext",
    t("splitPercentage", { original: percent, gradcam: 100 - percent })
  );
}

function updateFilm() {
  byId("invert-image").setAttribute("aria-pressed", String(inverted));
  const viewport = byId("viewport");
  if (!view.width || !viewport.clientWidth || !viewport.clientHeight) return;
  const fit = Math.min(
    viewport.clientWidth / view.width,
    viewport.clientHeight / view.height,
  );
  const film = byId("film");
  film.style.width = `${view.width * fit * zoom}px`;
  film.style.height = `${view.height * fit * zoom}px`;
  const brightness = Number(byId("brightness").value);
  const contrast = Number(byId("contrast").value);
  const opacity = Number(byId("opacity").value);
  const filter =
    `brightness(${1 + brightness / 100}) contrast(${1 + contrast / 100}) ` +
    `invert(${inverted ? 1 : 0})`;

  // A separate heatmap layer keeps its colors. Older services send one merged picture.
  const layered = view.overlay_is_layer === true;
  film.style.filter = layered ? "" : filter;
  byId("xray").style.filter = layered ? filter : "";

  byId("brightness-value").value = brightness;
  byId("contrast-value").value = contrast;
  byId("opacity-value").value = `${opacity}%`;
  const overlay = byId("overlay");
  overlay.hidden = mode === "original" || !view.overlay;
  // The merged picture already contains the heatmap at 45% strength.
  overlay.style.opacity = layered ? opacity / 100 : Math.min(1, opacity / 45);
  updateSplit();
  viewport.style.cursor = zoom > 1 ? (drag ? "grabbing" : "grab") : "default";
  byId("zoom-value").textContent = `${Math.round(zoom * 100)}%`;
  const usable = Boolean(view.image_url) && view.phase !== "analyzing";
  byId("zoom-out").disabled = !usable || zoom <= 1;
  byId("zoom-in").disabled = !usable || zoom >= 5;
}
new ResizeObserver(updateFilm).observe(byId("viewport"));
for (const id of ["brightness", "contrast", "opacity"]) {
  byId(id).oninput = updateFilm;
}

// Keeps the point under the cursor (or the center) in place while zooming.
function changeZoom(factor, clientX, clientY) {
  const vp = byId("viewport");
  if (!view.image_url || view.phase === "analyzing") return;
  const before = byId("film").getBoundingClientRect();
  if (!before.width || !before.height) return;
  const box = vp.getBoundingClientRect();
  const px = clientX === undefined ? vp.clientWidth / 2 : clientX - box.left;
  const py = clientY === undefined ? vp.clientHeight / 2 : clientY - box.top;
  const cx = (box.left + px - before.left) / before.width;
  const cy = (box.top + py - before.top) / before.height;

  zoom = Math.max(1, Math.min(5, zoom * factor));
  updateFilm();
  const film = byId("film");
  vp.scrollLeft = cx * film.offsetWidth - px;
  vp.scrollTop = cy * film.offsetHeight - py;
}
const vp = byId("viewport");
vp.onpointerdown = event => {
  if (zoom <= 1 || event.button !== 0) return;
  vp.setPointerCapture(event.pointerId);
  drag = [event.clientX, event.clientY, vp.scrollLeft, vp.scrollTop];
  vp.style.cursor = "grabbing";
};
vp.onpointermove = event => {
  if (!drag) return;
  vp.scrollLeft = drag[2] - (event.clientX - drag[0]);
  vp.scrollTop = drag[3] - (event.clientY - drag[1]);
};
vp.onpointerup = vp.onpointercancel = vp.onlostpointercapture = () => {
  drag = null;
  vp.style.cursor = zoom > 1 ? "grab" : "default";
};

vp.addEventListener("wheel", event => {
  if (!view.image_url || view.phase === "analyzing") return;
  event.preventDefault();
  const pixels = event.deltaY * (event.deltaMode === 1 ? 16 : 1);
  // Pinch gestures arrive as small ctrl+wheel steps.
  const speed = event.ctrlKey ? 0.01 : 0.002;
  changeZoom(Math.exp(-Math.max(-150, Math.min(150, pixels)) * speed),
    event.clientX, event.clientY);
}, { passive: false });

function fitImage() {
  zoom = 1;
  vp.scrollTo(0, 0);
  updateFilm();
}

vp.ondblclick = event => {
  if (event.target.closest("#split-divider")) return;
  if (zoom > 1) fitImage();
  else changeZoom(2, event.clientX, event.clientY);
};

const legendToggle = byId("legend-toggle");
const legendPopover = byId("legend-popover");

function setLegendOpen(open) {
  legendPopover.hidden = !open;
  legendToggle.setAttribute("aria-expanded", String(open));
}

legendToggle.onclick = () => setLegendOpen(legendPopover.hidden);

document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !legendPopover.hidden) {
    setLegendOpen(false);
    legendToggle.focus();
  }
});

document.addEventListener("click", event => {
  if (!legendPopover.hidden
    && !legendPopover.contains(event.target)
    && !legendToggle.contains(event.target)) {
    setLegendOpen(false);
  }
});

vp.onkeydown = event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  switch (event.key) {
    case "+": case "=": changeZoom(1.25); break;
    case "-": changeZoom(1 / 1.25); break;
    case "0": fitImage(); break;
    default: return;
  }
  event.preventDefault();
};
vp.tabIndex = 0;
function setSplitPercent(value) {
  splitPercent = Math.max(0, Math.min(100, value));
  updateSplit();
}

function moveSplitToPointer(event) {
  const film = byId("film").getBoundingClientRect();
  if (film.width > 0) {
    setSplitPercent(((event.clientX - film.left) / film.width) * 100);
  }
}
splitDivider.onpointerdown = event => {
  if (!event.isPrimary || event.button !== 0) return;
  // Grabbing the divider should not start panning the X-ray.
  event.stopPropagation();
  splitDivider.focus({ preventScroll: true });
  splitDivider.setPointerCapture(event.pointerId);
  moveSplitToPointer(event);
};
splitDivider.onpointermove = event => {
  if (!splitDivider.hasPointerCapture(event.pointerId)) return;
  event.stopPropagation();
  moveSplitToPointer(event);
};
splitDivider.onkeydown = event => {
  const step = event.shiftKey ? 10 : 1;
  switch (event.key) {
    case "ArrowLeft": setSplitPercent(splitPercent - step); break;
    case "ArrowRight": setSplitPercent(splitPercent + step); break;
    case "Home": setSplitPercent(0); break;
    case "End": setSplitPercent(100); break;
    default: return;
  }
  event.preventDefault();
  event.stopPropagation();
};
byId("zoom-out").onclick = () => changeZoom(1 / 1.25);
byId("zoom-in").onclick = () => changeZoom(1.25);
byId("invert-image").onclick = () => {
  inverted = !inverted;
  updateFilm();
};

byId("fit-image").onclick = fitImage;

byId("reset-image").onclick = () => {
  resetDisplay();
  updateFilm();
};
function selectFinding(name, targetMode = "cam") {
  if (!view.result || view.map_status === "loading") return;
  mode = targetMode;
  if (name === view.selected && view.map_status === "available") {
    paint();
    return;
  }
  emit({ kind: "select_finding", image_id: view.image_id, name });
}
modes[0].onclick = () => { mode = "original"; paint(); };
modes[1].onclick = () => selectFinding(view.selected, "cam");
modes[2].onclick = () => selectFinding(view.selected, "split");
// Scores and cutoffs. With two decimals the cutoffs of rare findings read as "0.00" (Hernia's
// is 0.0013), so values below 0.1 keep two significant digits. Same rule as score_text in
// services/report.py.
function formatScore(value) {
  if (value >= 0.1) return value.toFixed(2);
  if (value >= 0.001) return value.toPrecision(2);
  return "<0.001";
}

function findingRow(name, score, result) {
  const li = document.createElement("li");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "finding-grid";
  button.disabled = view.map_status === "loading";
  button.setAttribute("aria-pressed", String(name === view.selected));
  const flagged = result.applied && result.detected.includes(name);
  const status = !result.applied ? copy[locale].unknown
    : flagged ? copy[locale].flagged : copy[locale].below;
  const title = document.createElement("span");
  title.textContent = `${label(name)}${flagged ? " ⚑" : ""}`;
  const bar = document.createElement("span");
  bar.className = "bar";
  const fill = document.createElement("span");
  fill.className = score >= 0.5 ? "red" : score >= 0.3 ? "amber" : "green";
  fill.style.width = `${score * 100}%`;
  bar.append(fill);
  const cutoff = result.cutoffs?.[name];
  const hasCutoff = result.applied && Number.isFinite(cutoff)
    && cutoff >= 0 && cutoff <= 1;
  if (hasCutoff) {
    const tick = document.createElement("i");
    tick.style.left = `${cutoff * 100}%`;
    bar.append(tick);
  }
  const value = document.createElement("span");
  value.textContent = formatScore(score);
  value.title = String(score);
  const threshold = document.createElement("span");
  threshold.textContent = hasCutoff ? formatScore(cutoff) : "—";
  button.title = `${label(name)} · ${status}`;
  button.setAttribute("aria-label",
    `${label(name)}, ${score}, ${status}, ${copy[locale].cutoff} ${threshold.textContent}`);
  button.append(title, bar, value, threshold);
  button.onclick = () => selectFinding(name);
  li.append(button);
  return li;
}

function paintResults(result) {
  const words = copy[locale];
  const entries = Object.entries(result.scores).sort((a, b) => b[1] - a[1]);
  const count = result.detected.length;
  const summary = !result.applied ? words.noThresholds
    : count ? t("flaggedCount", { count, total: entries.length })
      : words.noFlags;
  one(".status").textContent = result.applied
    ? t("flaggedCount", { count, total: entries.length })
    : words.unknown;
  one(".status").classList.toggle("has-flags", result.applied && count > 0);
  const banner = byId("result-banner");
  banner.hidden = result.applied && count > 0;
  banner.textContent = summary;
  const head = byId("table-head");
  head.replaceChildren();
  for (const text of [t("finding"), t("scoreScale"),
  t("score"), words.cutoff]) {
    const span = document.createElement("span");
    span.textContent = text;
    head.append(span);
  }
  byId("rows").replaceChildren(...entries.map(([n, s]) => findingRow(n, s, result)));
  const flagged = one(".flagged p");
  flagged.replaceChildren();
  if (!result.applied || !count) {
    flagged.textContent = !result.applied ? words.noThresholds :
      `${words.noFlags} ${t("humanReviewRequired")}`;
  } else {
    for (const name of result.detected) {
      const btn = document.createElement("button");
      btn.className = "flag-card";
      btn.disabled = view.map_status === "loading";
      btn.textContent = `⚑ ${label(name)} · ${formatScore(result.scores[name])}`;
      btn.onclick = () => selectFinding(name);
      flagged.append(btn);
    }
  }
}

function paintErrors() {
  const problem = view.upload_problem;
  const hasImage = Boolean(view.image_url);
  const failed = view.phase === "error";
  const words = copy[locale];
  // An invalid first upload replaces onboarding. An invalid replacement
  // offers a way back to the current study with its results intact.
  byId("upload-failure").hidden = !problem;
  one(".welcome").hidden = hasImage || Boolean(problem);
  byId("loaded").hidden = !hasImage || Boolean(problem);
  const emptyHint = one(".results-empty p");
  emptyHint.textContent = problem
    ? t("chooseSupportedFile")
    : words.emptyBody;
  if (problem) {
    const reasons = {
      too_large: both(
        "The limit is 10 MB for PNG and JPEG, and 17 MB for DICOM.",
        "PNG와 JPEG는 10 MB, DICOM은 17 MB까지 가능합니다."
      ),
      unsupported: both(
        "Choose a PNG, JPEG or DICOM image.",
        "PNG, JPEG 또는 DICOM 영상을 선택하세요."
      ),
      empty: both("This file is empty.", "빈 파일입니다."),
      too_many_pixels: both(
        "The image is too large. The limit is 8,192 pixels per side and 16 megapixels.",
        "영상이 너무 큽니다. 한 변 8,192픽셀, 전체 1,600만 픽셀까지 가능합니다."
      ),
      unreadable: both(
        "The image could not be opened. Choose another file.",
        "영상을 열 수 없습니다. 다른 파일을 선택하세요."
      ),
      dicom_invalid: both(
        "This DICOM file is damaged or incomplete.",
        "DICOM 파일이 손상되었거나 불완전합니다."
      ),
      dicom_no_image: both(
        "This DICOM file contains no image.",
        "이 DICOM 파일에는 영상이 없습니다."
      ),
      dicom_modality: both(
        "Only X-ray DICOM files are supported. CT, MRI and ultrasound are not.",
        "X선 DICOM 파일만 지원합니다. CT, MRI, 초음파는 지원하지 않습니다."
      ),
      dicom_multiframe: both(
        "This DICOM file has several images. Choose a file with one image.",
        "이 DICOM 파일에는 여러 영상이 있습니다. 영상이 하나인 파일을 선택하세요."
      ),
      dicom_color: both(
        "Color DICOM files are not supported.",
        "컬러 DICOM 파일은 지원하지 않습니다."
      ),
      dicom_burned_in: both(
        "Patient details may be printed on this image, so it was not opened.",
        "영상에 환자 정보가 포함되어 있을 수 있어 열지 않았습니다."
      ),
      dicom_size: both(
        "The image size in this DICOM file is not supported.",
        "이 DICOM 파일의 영상 크기는 지원하지 않습니다."
      ),
      dicom_orientation: both(
        "This DICOM image is rotated. Rotate it upright and try again.",
        "회전된 DICOM 영상입니다. 바로 세운 뒤 다시 시도하세요."
      ),
      dicom_compressed: both(
        "This DICOM compression is not supported. Export it as uncompressed DICOM.",
        "지원하지 않는 DICOM 압축 방식입니다. 비압축 DICOM으로 내보내세요."
      ),
      multiple: both(
        "Choose one image at a time.",
        "영상을 한 번에 하나씩 선택하세요."
      ),
    };
    byId("upload-error-title").textContent =
      t("uploadFailed");
    const fileDetails = [];
    if (problem.name) fileDetails.push(problem.name);
    if (Number.isFinite(problem.size)) {
      fileDetails.push(`${(problem.size / 1048576).toFixed(1)} MB`);
    }
    byId("upload-error-file").textContent = fileDetails.join(" · ");
    byId("upload-error-file").hidden = !fileDetails.length;
    byId("upload-error-reason").textContent = reasons[problem.reason] ?? reasons.unreadable;
    byId("choose-another").textContent = t("chooseAnotherFile");
    byId("keep-current").hidden = !hasImage;
    byId("keep-current").textContent = t("keepCurrent");
  }
  byId("analysis-failure").hidden = !failed || Boolean(problem);
  byId("analyze").hidden = failed;
  one(".status").classList.toggle("is-failed", failed);
  if (!failed) return;
  const reasons = {
    timeout: t("analysisTimeout"),
    connection: t("analysisConnection"),
    rejected: t("analysisRejected"),
    invalid_response: t("analysisInvalidResponse"),
    service: t("analysisServiceError"),
    rate_limited: words.rateLimited,
    busy: words.serviceBusy,
    too_large: words.imageTooLarge,
    unsupported_format: words.unsupportedFormat,
    unreadable: words.unreadableImage,
  };
  one(".status").textContent = t("failed");
  byId("ready-title").textContent = t("noResults");
  byId("summary").textContent = t("lastAnalysisFailed");
  byId("analysis-error-title").textContent =
    t("analysisIncomplete");
  byId("analysis-error-reason").textContent =
    view.analysis_error === "timeout"
      ? t("analysisTimeoutRetained")
      : (reasons[view.analysis_error] ?? reasons.service) + " " +
      t("imageRetained");
  byId("retry-analysis").hidden = ["too_large", "unsupported_format", "unreadable", "rejected"].includes(view.analysis_error);
  byId("retry-analysis").textContent = words.retry;
  byId("replace-failed").textContent = words.replace;
}

function paintOperatingPoints(done, locked) {
  const points = (done && view.result.operating_points) || {};
  // Results without operating points (no cutoffs, or an older API): the switch is hidden.
  const offered = !done || Object.keys(points).length > 0;
  const active = (done && view.result.operating_point) || view.preferred_point || DEFAULT_POINT;
  one(".operating-points").hidden = !offered;
  byId("point-note").hidden = !offered;
  byId("point-badge").textContent = offered ? t(`point_${active}`) : t("readOnly");
  byId("point-note").textContent = t(`pointNote_${active}`);
  pointButtons.forEach(button => {
    const point = button.dataset.point;
    button.textContent = t(`point_${point}`);
    button.disabled = locked || !Object.hasOwn(points, point);
    button.setAttribute("aria-pressed", String(point === active));
  });
}

function paintModelInfo() {
  const result = view.result;
  const version = result?.model_version;
  const afterAnalysis = t("availableAfterAnalysis");
  const unavailable = t("unavailable");
  // The API returns the bundle version. These are the documented details
  // for the ensemble shown in the original VisionX dashboard.
  const showEnsembleProfile = !result || version === "2026_11_23_ensemble";
  byId("model-architecture").textContent = showEnsembleProfile
    ? t("ensembleArchitecture")
    : unavailable;
  byId("model-gradcam-source").textContent = showEnsembleProfile
    ? t("gradcamModel")
    : unavailable;
  byId("model-version").textContent = result
    ? version || unavailable
    : afterAnalysis;
  const ms = result?.inference_time_ms;
  const time = byId("model-time");
  if (Number.isFinite(ms) && ms >= 0) {
    const formatted = new Intl.NumberFormat(locale, {
      maximumFractionDigits: 0,
    }).format(ms);
    time.textContent = `${formatted} ms`;
  } else {
    time.textContent = result ? unavailable : afterAnalysis;
  }
}

// The dashboard gives up on the API after about a minute and reports an error, so a loading
// cover still up well after that means the page lost its connection to the Streamlit server.
// Streamlit's own notice for that can be closed and its status indicator is hidden on this
// page, so the cover says so instead of spinning forever.
const STALLED_AFTER_MS = 90_000;
let stallKey = null;
let stallTimer = 0;
let stalled = false;

function watchStall(key) {
  if (key === stallKey) return;
  stallKey = key;
  stalled = false;
  clearTimeout(stallTimer);
  if (key) {
    stallTimer = setTimeout(() => {
      stalled = true;
      paint();
    }, STALLED_AFTER_MS);
  }
}

function paint() {
  const words = copy[locale];
  const hasImage = Boolean(view.image_url);
  const busy = view.phase === "analyzing";
  const done = Boolean(view.result);
  const fetching = view.map_status === "loading";
  watchStall(busy || fetching
    ? [view.image_id, view.phase, view.map_status, view.selected].join("|") : null);
  const registering = Boolean(pendingSample || pendingUpload);
  if (imageId !== view.image_id) {
    imageId = view.image_id;
    assessment = "";
    lastSelection = null;
    mode = "original";
    patient = { age: "", sex: "", projection: "", studyDate: "" };
    pendingReplacement = null;
    if (patientDialog.open) patientDialog.close();
    if (reportDialog.open) reportDialog.close();
    if (replaceDialog.open) replaceDialog.close();
    resetDisplay();
  }
  if (view.selected !== lastSelection) {
    lastSelection = view.selected;
    if (view.selected && fetching && mode !== "split") mode = "cam";
  }
  const noMap = view.map_status === "unavailable";
  const mapError = view.map_status === "error";
  if (noMap || mapError) mode = "original";
  one(".welcome").hidden = hasImage;
  byId("loaded").hidden = !hasImage;
  byId("analysis").hidden = !hasImage;
  one(".results-empty").hidden = hasImage;
  byId("ready-panel").hidden = done;
  byId("skeleton").hidden = !busy;
  byId("result-table").hidden = !done;
  byId("review").hidden = !done;
  const xray = byId("xray");
  if (!hasImage) xray.removeAttribute("src");
  else if (xray.getAttribute("src") !== view.image_url) xray.src = view.image_url;
  const overlay = byId("overlay");
  if (!view.overlay) overlay.removeAttribute("src");
  else if (overlay.getAttribute("src") !== view.overlay) overlay.src = view.overlay;
  one(".image-name").textContent = hasImage ? view.filename : words.noImage;
  one(".image-card small").hidden = hasImage;
  byId("image-meta").hidden = byId("patient-details").hidden = !hasImage;
  byId("input-warning").hidden = !hasImage || !view.colored || Boolean(view.upload_problem);
  if (hasImage && !registering) {
    const gray = /^(1|L|LA|I|F)(;.*)?$/.test(view.color_mode);
    byId("image-meta").textContent =
      `${view.image_format} · ${view.dimensions} · ` +
      `${(view.size_bytes / 1048576).toFixed(1)} MB · ` +
      (gray ? t("grayscale") : view.color_mode);
  }
  byId("upload").querySelector("span").textContent = hasImage ? words.replace : words.uploadImage;
  byId("image-meta").hidden = !hasImage || registering;
  byId("sample").disabled = registering;
  byId("sample-dicom").disabled = registering;
  byId("upload").disabled = busy || fetching || registering;
  one(".status").classList.remove("has-flags");
  one(".status").textContent = busy ? words.analyzing : words.notAnalyzed;
  one(".flagged p").textContent = words.afterAnalysis;
  one(".viewer-head > span").textContent = !hasImage ? words.viewerTitle
    : mode !== "original" && view.selected ? `Grad-CAM · ${label(view.selected)}`
      : t("chestXray");
  byId("loading-cover").hidden = !(busy || fetching);
  byId("loading-title").textContent = stalled ? t("stillWaiting")
    : fetching ? t("generatingGradcam") : words.analyzing;
  byId("loading-description").textContent =
    t(stalled ? "stalledDescription" : "analysisLoadingDescription");
  byId("ready-panel").classList.toggle("working", busy);
  byId("ready-title").textContent = view.phase === "error" ? words.error : words.ready;
  byId("summary").textContent = view.phase === "error" ? words.errorBody : words.readyBody;
  byId("analyze").disabled = busy || registering;
  byId("retry-analysis").disabled = busy || registering;
  byId("analyze").textContent = busy ? words.analyzing
    : view.phase === "error" ? words.retry : words.action;
  one(".display h2").textContent = done
    ? t("heatmapControls") : words.display;
  byId("brightness-name").textContent = words.brightness;
  byId("contrast-name").textContent = words.contrast;
  byId("opacity-name").textContent = t("heatmapOpacity");
  const showHeat = Boolean(view.overlay) && mode !== "original";
  byId("opacity-row").hidden = !showHeat;
  // Measured on the NIH boxes (#153): heatmaps of findings below their cutoff hit the box 1 time in 20.
  const belowCutoff = done && view.result.applied === true && Boolean(view.selected)
    && !view.result.detected.includes(view.selected);
  const caution = byId("map-caution");
  caution.hidden = !(showHeat && belowCutoff);
  caution.textContent = caution.hidden ? "" : t("belowCutoffMap", { finding: label(view.selected) });
  const legend = byId("heat-legend");
  legend.hidden = !hasImage || Boolean(view.upload_problem);
  legend.classList.toggle("legend-inactive", !showHeat);
  legend.setAttribute("aria-hidden", String(!showHeat));
  byId("weak").textContent = t("lowerInfluence");
  byId("strong").textContent = t("higherInfluence");
  one(".display p").textContent = !hasImage ? words.hintEmpty
    : showHeat ? t("opacityDescription")
      : t("opacityUnavailable");
  for (const input of document.querySelectorAll(".sliders input")) {
    input.disabled = !hasImage || busy;
  }
  for (const button of tools) button.disabled = !hasImage || busy;
  one(".tools").style.opacity = hasImage ? "1" : "";
  one(".sliders").style.opacity = hasImage ? "1" : "";
  one(".tool-row small").textContent = hasImage
  ? both(
      "Scroll to zoom, drag to move",
      "스크롤하여 확대, 드래그하여 이동"
    )
  : words.toolEmpty;

  const invertLabel = t("invertImage");
  byId("invert-image").title = invertLabel;
  byId("invert-image").setAttribute("aria-label", invertLabel);
  modes.forEach((button, i) => {
    button.disabled = !hasImage || busy || fetching || (i > 0 && !done);
    button.setAttribute("aria-pressed", String(
      hasImage && ["original", "cam", "split"][i] === mode));
  });
  const message = byId("map-message");
  message.hidden = !(noMap || mapError);
  message.textContent = noMap
    ? t("gradcamUnavailable", { finding: label(view.selected) })
    : t(({ rate_limited: "rateLimited", busy: "serviceBusy", too_large: "imageTooLarge",
      unsupported_format: "unsupportedFormat", unreadable: "unreadableImage",
      timeout: "gradcamTimeout", connection: "gradcamConnection" })[view.map_error] ?? "gradcamError");
  const legendNote = one('[data-i18n="legendNote"]');
  if (legendNote) {
  if (done && view.result.applied !== true) {
    legendNote.textContent = t("legendWithoutThresholds");
  } else {
    legendNote.textContent = t("legendNote");
  }
}
  if (done) paintResults(view.result);
  exportButton.textContent = t("exportPdfReport");
  exportButton.disabled = !done || fetching;
  byId("review-title").textContent = t("reviewerAssessment");
  byId("review-status").textContent = assessment
    ? (assessment === "normal" ? t("normal") : t("abnormal"))
    : t("notReviewed");
  document.querySelectorAll("[data-review]").forEach(button => {
    button.textContent = button.dataset.review === "normal"
      ? t("normal") : t("abnormal");
    button.setAttribute("aria-pressed", String(assessment === button.dataset.review));
  });

  if (done && reportDialog.open) paintReport();
  paintOperatingPoints(done, busy || fetching);
  paintModelInfo();
  paintPatientDetails();
  paintErrors();
  if (registering) {
    const preparing = t("preparingImage");
    one(".status").textContent = preparing;
    byId("ready-title").textContent = preparing;
    byId("analyze").textContent = preparing;
    byId("summary").textContent = t("preparingImageDescription");
  }
  updateFilm();
  updateScrollCues();
}
byId("skeleton").replaceChildren(...Array.from({ length: 10 }, () => {
  const row = document.createElement("div");
  row.className = "skeleton-row";
  return row;
}));
function updateScrollCues() {
  for (const el of [one("main > aside"), byId("analysis")]) {
    el.classList.toggle("fade-top", el.scrollTop > 1);
    el.classList.toggle("fade-bottom",
      el.scrollHeight - el.clientHeight - el.scrollTop > 1);
  }
  const analysis = byId("analysis");
  const pill = byId("more-below");
  const bottom = analysis.getBoundingClientRect().bottom;
  const hidden = analysis.hidden ? 0 : [...document.querySelectorAll("#rows li")]
    .filter(row => row.getBoundingClientRect().bottom > bottom + 1).length;
  pill.hidden = hidden === 0;
  if (hidden) {
    pill.textContent = t(hidden === 1 ? "moreFindingsOne" : "moreFindingsMany",
      { count: hidden });
    pill.style.top =
      `${analysis.offsetTop + analysis.clientHeight - pill.offsetHeight - 8}px`;
  }
}
one("main > aside").addEventListener("scroll", updateScrollCues, { passive: true });
byId("analysis").addEventListener("scroll", updateScrollCues, { passive: true });
window.addEventListener("resize", updateScrollCues);
new ResizeObserver(updateScrollCues).observe(one("main"));
byId("more-below").onclick = () => {
  const analysis = byId("analysis");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  analysis.scrollTo({ top: analysis.scrollHeight, behavior: calm ? "auto" : "smooth" });
};

function requestAnalysis() {
  if (pendingSample || !view.image_id || !["ready", "error"].includes(view.phase)) return;
  byId("analyze").disabled = true;
  byId("retry-analysis").disabled = true;
  emit({ kind: "analyze", image_id: view.image_id });
}
byId("analyze").onclick = requestAnalysis;
byId("retry-analysis").onclick = requestAnalysis;
byId("choose-another").onclick = () => picker.click();
byId("replace-failed").onclick = startUpload;
byId("keep-current").onclick = () => emit({ kind: "dismiss_upload" });
document.querySelectorAll("[data-review]").forEach(button => {
  button.onclick = () => {
    assessment = button.dataset.review;
    paint();
  };
});
// Keep a reference so the decoded sample stays available.
let preloadedSample = null;
let samplePreloadPromise = null;
function preloadSample() {
  if (preloadedSample) return Promise.resolve();
  if (!samplePreloadPromise) {
    samplePreloadPromise = fetchSamplePreview();
  }
  return samplePreloadPromise;
}

async function fetchSamplePreview() {
  try {
    const response = await fetch(
      new URL("assets/sample-xray.png", document.baseURI)
    );
    if (!response.ok) return;
    const blob = await response.blob();
    // Match the data URL used by Python when loading the sample.
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });
    const image = new Image();
    image.src = dataUrl;
    await image.decode();
    preloadedSample = image;
  } catch {
    // Streamlit can still register and display the sample if preloading fails.
  } finally {
    samplePreloadPromise = null;
  }
}

function scheduleSamplePreload() {
  if ("requestIdleCallback" in window) {
    window.requestIdleCallback(preloadSample, { timeout: 2000 });
  } else {
    window.setTimeout(preloadSample, 0);
  }
}
// Start sample preloading after the initial viewer and fonts are visible.
if (window.visionXStartup?.ready) {
  scheduleSamplePreload();
} else if (window.visionXStartup) {
  window.addEventListener("visionx:ready", scheduleSamplePreload, { once: true });
} else if (document.readyState === "complete") {
  scheduleSamplePreload();
} else {
  window.addEventListener("load", scheduleSamplePreload, { once: true });
}
