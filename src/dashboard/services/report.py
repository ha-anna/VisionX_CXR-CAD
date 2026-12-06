"""Build the PDF report: one summary page, then one page per chosen finding."""

from datetime import datetime, timedelta, timezone
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from services.images import heatmap_on_image
from settings import FONTS_DIR

WIDTH, HEIGHT = A4
MARGIN = 48
INNER = WIDTH - 2 * MARGIN
INK, MUTED, LINE = HexColor("#14161B"), HexColor("#525B69"), HexColor("#DDE2EA")
SOFT, WARN = HexColor("#EDF0F5"), HexColor("#A8380A")
BANDS = {"low": HexColor("#1F9D57"), "mid": HexColor("#E8A400"), "high": HexColor("#DC3B30")}
HEAT = [HexColor(value) for value in ("#000080", "#0000FF", "#00FFFF", "#FFFF00", "#FF0000")]

KO_NAMES = {
    "Atelectasis": "무기폐",
    "Cardiomegaly": "심비대",
    "Effusion": "흉수",
    "Infiltration": "폐 침윤",
    "Mass": "종괴",
    "Nodule": "결절",
    "Pneumonia": "폐렴",
    "Pneumothorax": "기흉",
    "Consolidation": "폐 경화",
    "Edema": "폐부종",
    "Emphysema": "폐기종",
    "Fibrosis": "폐섬유화",
    "Pleural_Thickening": "흉막 비후",
    "Hernia": "탈장",
}

TEXT = {
    "en": {
        "title": "Chest X-ray AI report",
        "notice": "Educational prototype. Not for clinical diagnosis.",
        "date": "Analyzed",
        "image": "Image",
        "model": "Model",
        "operating_point": "Operating point",
        "point_youden_j": "Balanced (Youden's J)",
        "point_sensitivity_90": "High sensitivity (sensitivity 90%)",
        "point_specificity_90": "High specificity (specificity 90%)",
        "patient": "Patient (entered by user)",
        "assessment": "Reviewer assessment",
        "none": "Not reviewed",
        "normal": "Normal",
        "abnormal": "Abnormal",
        "age": "Age {}",
        "female": "Female",
        "male": "Male",
        "other": "Other",
        "view": "View {}",
        "study": "Study date {}",
        "finding": "Finding",
        "score": "Score",
        "cutoff": "Cutoff",
        "status": "Status",
        "flagged": "Flagged",
        "below": "Below cutoff",
        "unknown": "Not evaluated",
        "count": "{} of {} findings flagged",
        "no_flags": "No findings met their cutoff. This does not mean the X-ray is normal.",
        "no_cutoffs": "Cutoffs were not applied, so no finding could be flagged.",
        "explain": "Each finding has its own cutoff. A finding is flagged when its score reaches "
        "that cutoff, so a low score can still be flagged. Bar colors only show the score range "
        "(green below 0.3, amber 0.3 to 0.5, red 0.5 and above). The black mark is the cutoff.",
        "explain_none": "The service returned scores without cutoffs. Bar colors only show the "
        "score range (green below 0.3, amber 0.3 to 0.5, red 0.5 and above).",
        "original": "Original image",
        "cam": "Grad-CAM",
        "weak": "Lower influence",
        "strong": "Higher influence",
        "caption": "Warm colors mark areas that raised this score the most. They show what the "
        "model looked at, not the exact place or outline of a disease. The heatmap averages the "
        "DenseNet-121 models (all folds); the scores come from the full ensemble.",
        "cam_empty": "No heatmap: no area of the image raised this score.",
        "cam_error": "The heatmap could not be loaded. The original image is shown instead.",
        "page": "Page {} of {}",
    },
    "ko": {
        "title": "흉부 X선 AI 보고서",
        "notice": "교육용 프로토타입입니다. 임상 진단에 사용할 수 없습니다.",
        "date": "분석 일시",
        "image": "영상",
        "model": "모델",
        "operating_point": "운영점",
        "point_youden_j": "균형 (Youden J)",
        "point_sensitivity_90": "고민감도 (민감도 90%)",
        "point_specificity_90": "고특이도 (특이도 90%)",
        "patient": "환자 정보 (직접 입력)",
        "assessment": "검토자 판정",
        "none": "미검토",
        "normal": "정상",
        "abnormal": "비정상",
        "age": "{}세",
        "female": "여성",
        "male": "남성",
        "other": "기타",
        "view": "촬영 방향 {}",
        "study": "촬영일 {}",
        "finding": "소견",
        "score": "점수",
        "cutoff": "기준값",
        "status": "상태",
        "flagged": "기준값 이상",
        "below": "기준값 미만",
        "unknown": "평가되지 않음",
        "count": "{1}개 소견 중 {0}개가 기준값 이상",
        "no_flags": "기준값에 도달한 소견이 없습니다. 정상이라는 의미는 아닙니다.",
        "no_cutoffs": "기준값이 적용되지 않아 소견을 판단할 수 없습니다.",
        "explain": "소견마다 기준값이 다릅니다. 점수가 기준값 이상이면 표시되므로 낮은 점수도 "
        "표시될 수 있습니다. 막대 색상은 점수 구간만 나타냅니다(초록 0.3 미만, 노랑 0.3 이상 "
        "0.5 미만, 빨강 0.5 이상). 검은 선은 기준값입니다.",
        "explain_none": "서비스가 기준값 없이 점수만 반환했습니다. 막대 색상은 점수 구간만 "
        "나타냅니다(초록 0.3 미만, 노랑 0.3 이상 0.5 미만, 빨강 0.5 이상).",
        "original": "원본 영상",
        "cam": "Grad-CAM",
        "weak": "기여도 낮음",
        "strong": "기여도 높음",
        "caption": "따뜻한 색은 이 점수를 가장 크게 높인 영역입니다. 모델이 주목한 부분을 "
        "나타내며, 질환의 정확한 위치나 경계를 뜻하지 않습니다. 히트맵은 DenseNet-121 "
        "모델(전체 폴드)의 평균이며, 점수는 전체 앙상블에서 계산합니다.",
        "cam_empty": "히트맵 없음: 이 점수를 높인 영역이 없습니다.",
        "cam_error": "히트맵을 불러오지 못해 원본 영상만 표시합니다.",
        "page": "{} / {} 페이지",
    },
}


def register_fonts():
    for name, file in (("VX", "NotoSansKR-Regular.ttf"), ("VX-Bold", "NotoSansKR-Bold.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(FONTS_DIR / file)))


def printable(text):
    """Replace characters the embedded font cannot draw."""
    known = pdfmetrics.getFont("VX").face.charToGlyph
    return "".join(char if ord(char) in known else "?" for char in text)


def score_text(value):
    """Two decimals, or two significant digits below 0.1, so small cutoffs such as Hernia's
    (0.0013) do not print as 0.00. Same rule as formatScore in the viewer."""
    if value >= 0.1:
        return f"{value:.2f}"
    if value >= 0.001:
        return f"{value:#.2g}"
    return "<0.001"


def finding_name(name, locale):
    return KO_NAMES.get(name, name) if locale == "ko" else name.replace("_", " ")


class Report:
    def __init__(self, xray, view, request, maps):
        register_fonts()
        self.buffer = BytesIO()
        self.pdf = Canvas(self.buffer, pagesize=A4, pageCompression=1)
        self.xray, self.view, self.request, self.maps = xray, view, request, maps
        self.result, self.words = view["result"], TEXT[request.locale]
        self.pages = 1 + len(request.findings)
        self.page = 0
        self.y = HEIGHT - MARGIN
        self.pdf.setTitle(self.words["title"])
        self.pdf.setAuthor("VisionX")

    def text(self, x, value, size=10, bold=False, color=INK, right=False):
        self.pdf.setFillColor(color)
        self.pdf.setFont("VX-Bold" if bold else "VX", size)
        draw = self.pdf.drawRightString if right else self.pdf.drawString
        draw(x, self.y, value)

    def paragraph(self, value, size=9, color=MUTED, bold=False):
        font = "VX-Bold" if bold else "VX"
        for line in simpleSplit(value, font, size, INNER):
            self.text(MARGIN, line, size, bold, color)
            self.y -= size * 1.55

    def start_page(self, heading):
        self.page += 1
        self.y = HEIGHT - MARGIN - 14
        self.text(MARGIN, heading, 20, bold=True)
        self.text(WIDTH - MARGIN, "VisionX", 12, color=MUTED, right=True)
        self.y -= 20
        self.text(MARGIN, self.words["notice"], 9, bold=True, color=WARN)
        self.y -= 12
        self.pdf.setStrokeColor(LINE)
        self.pdf.line(MARGIN, self.y, WIDTH - MARGIN, self.y)
        self.y -= 20

    def end_page(self):
        self.y = 28
        self.text(MARGIN, self.words["notice"], 8, color=MUTED)
        self.text(
            WIDTH - MARGIN,
            self.words["page"].format(self.page, self.pages),
            8,
            color=MUTED,
            right=True,
        )
        self.pdf.showPage()

    def image(self, image, x, top, width, height):
        """Draw inside the box without stretching."""
        scale = min(width / image.width, height / image.height)
        w, h = image.width * scale, image.height * scale
        # JPEG keeps the file small enough to email. 1400 px stays sharp at this print size.
        copy = image.copy()
        copy.thumbnail((1400, 1400))
        data = BytesIO()
        copy.save(data, format="JPEG", quality=88)
        data.seek(0)
        self.pdf.drawImage(ImageReader(data), x + (width - w) / 2, top - h, w, h)
        return h

    def fact(self, label, value, x):
        self.text(x, label, 8, color=MUTED)
        for line in simpleSplit(printable(value), "VX", 10, MARGIN + INNER - x):
            self.y -= 14
            self.text(x, line, 10)
        self.y -= 18

    def status(self, name):
        if not self.result["applied"]:
            return "unknown"
        return "flagged" if name in self.result["detected"] else "below"

    def cutoff(self, name):
        value = self.result["cutoffs"].get(name)
        return value if isinstance(value, (int, float)) else None

    def analyzed_at(self):
        offset = timezone(timedelta(minutes=self.request.utc_offset_minutes))
        moment = datetime.fromisoformat(self.view["analyzed_at"]).astimezone(offset)
        return moment.strftime("%Y-%m-%d %H:%M ") + moment.tzname()

    def patient(self):
        patient, words = self.request.patient, self.words
        parts = [
            words["age"].format(patient["age"]) if patient.get("age") else "",
            words[patient["sex"]] if patient.get("sex") else "",
            words["view"].format(patient["projection"]) if patient.get("projection") else "",
            words["study"].format(patient["study_date"]) if patient.get("study_date") else "",
        ]
        return " · ".join(part for part in parts if part)

    def bar(self, x, width, score, cutoff):
        band = "high" if score >= 0.5 else "mid" if score >= 0.3 else "low"
        self.pdf.setFillColor(LINE)
        self.pdf.rect(x, self.y, width, 6, stroke=0, fill=1)
        self.pdf.setFillColor(BANDS[band])
        self.pdf.rect(x, self.y, width * score, 6, stroke=0, fill=1)
        if cutoff is not None:
            self.pdf.setFillColor(INK)
            self.pdf.rect(x + width * cutoff - 0.75, self.y - 2, 1.5, 10, stroke=0, fill=1)

    def summary(self):
        words, result = self.words, self.result
        self.start_page(words["title"])
        top, box = self.y, 215
        height = self.image(self.xray, MARGIN, top, box, 230)

        x = MARGIN + box + 24
        self.y = top - 8
        self.fact(words["date"], self.analyzed_at(), x)
        self.fact(words["image"], self.view["filename"], x)
        self.fact(words["model"], str(result["model_version"]), x)
        point_name = words.get(f"point_{result.get('operating_point')}")
        if result["applied"] and point_name:
            self.fact(words["operating_point"], point_name, x)
        patient = self.patient()
        if patient:
            self.fact(words["patient"], patient, x)
        self.fact(words["assessment"], words[self.request.assessment or "none"], x)
        self.y = min(self.y, top - height) - 28

        count = len(result["detected"])
        if not result["applied"]:
            headline = words["no_cutoffs"]
        elif count:
            headline = words["count"].format(count, len(result["scores"]))
        else:
            headline = words["no_flags"]
        self.paragraph(headline, 12, INK, bold=True)
        self.y -= 6

        score_x, cut_x, status_x = MARGIN + 305, MARGIN + 360, WIDTH - MARGIN - 4
        self.text(MARGIN + 4, words["finding"], 9, True, MUTED)
        self.text(score_x, words["score"], 9, True, MUTED, right=True)
        self.text(cut_x, words["cutoff"], 9, True, MUTED, right=True)
        self.text(status_x, words["status"], 9, True, MUTED, right=True)
        self.y -= 19
        for name, score in sorted(result["scores"].items(), key=lambda item: -item[1]):
            status, cutoff = self.status(name), self.cutoff(name)
            flagged = status == "flagged"
            if flagged:
                self.pdf.setFillColor(SOFT)
                self.pdf.rect(MARGIN, self.y - 5, INNER, 18, stroke=0, fill=1)
            self.text(MARGIN + 4, finding_name(name, self.request.locale), 10, flagged)
            self.bar(MARGIN + 130, 130, score, cutoff)
            self.text(score_x, score_text(score), 10, flagged, right=True)
            self.text(cut_x, "-" if cutoff is None else score_text(cutoff), 10, right=True)
            color = WARN if flagged else MUTED
            self.text(status_x, words[status], 10, flagged, color, right=True)
            self.y -= 18
        self.y -= 8
        self.paragraph(words["explain" if result["applied"] else "explain_none"])
        self.end_page()

    def legend(self, x, width):
        self.text(x, self.words["weak"], 8, color=MUTED)
        self.text(x + width, self.words["strong"], 8, color=MUTED, right=True)
        start, length = x + 72, width - 144
        self.pdf.saveState()
        path = self.pdf.beginPath()
        path.rect(start, self.y - 1, length, 8)
        self.pdf.clipPath(path, stroke=0, fill=0)
        self.pdf.linearGradient(start, self.y, start + length, self.y, HEAT)
        self.pdf.restoreState()

    def finding(self, name):
        words, locale = self.words, self.request.locale
        self.start_page(finding_name(name, locale))
        status, cutoff = self.status(name), self.cutoff(name)
        score = self.result["scores"][name]
        for label, value, color in (
            (words["score"], score_text(score), INK),
            (words["cutoff"], "-" if cutoff is None else score_text(cutoff), INK),
            (words["status"], words[status], WARN if status == "flagged" else INK),
        ):
            column = (words["score"], words["cutoff"], words["status"]).index(label)
            x, top = MARGIN + column * 110, self.y
            self.text(x, label, 9, color=MUTED)
            self.y -= 20
            self.text(x, value, 16, True, color)
            self.y = top
        self.y -= 44
        self.bar(MARGIN, INNER, score, cutoff)
        self.y -= 34

        found = self.maps.get(name)
        overlay, note = None, words["cam_error"]
        if found is not None and (found["layer"] or found["heatmap"]):
            try:
                overlay = heatmap_on_image(self.xray, found["heatmap"], found["layer"])
            except (ValueError, OSError):
                overlay = None
        elif found is not None:
            note = words["cam_empty"]

        half = (INNER - 16) / 2 if overlay else INNER
        right = MARGIN + half + 16
        self.text(MARGIN, words["original"], 10, True)
        if overlay:
            self.text(right, f"{words['cam']} · {finding_name(name, locale)}", 10, True)
        self.y -= 10
        height = self.image(self.xray, MARGIN, self.y, half, 430)
        if overlay:
            self.image(overlay, right, self.y, half, 430)
        self.y -= height + 20
        if overlay:
            self.legend(right, half)
            self.y -= 26
        self.paragraph(words["caption"] if overlay else note, 10)
        self.end_page()

    def build(self):
        self.summary()
        for name in self.request.findings:
            self.finding(name)
        self.pdf.save()
        return self.buffer.getvalue()


def build_report(xray, view, request, maps):
    return Report(xray, view, request, maps).build()
