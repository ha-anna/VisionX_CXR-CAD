"""Rebuild the designed SVGs: python3 render_diagrams.py (standard library only).
DOT files preserve the original logical graphs; this file owns the SVG layout.
Explicit opaque colors intentionally remain readable in either GitHub theme.
"""

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BG = "#f6f8fb"
INK = "#172b45"
MUTED = "#42566f"
LINE = "#64758b"
ACCENT = "#087b82"


class Diagram:
    def __init__(self, name, title, subtitle, height):
        self.name = name
        self.h = height
        self.nodes = {}
        self.edges = []
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(subtitle)}. All flow directions and labels are preserved from the accompanying DOT source.</desc>',
            f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 1 1 L 9 5 L 1 9" fill="none" stroke="{LINE}" stroke-width="1.7" stroke-linejoin="round"/></marker></defs>',
            f'<rect width="960" height="{height}" rx="20" fill="{BG}"/>',
            '<g font-family="Arial, Helvetica, sans-serif">',
            f'<rect x="36" y="36" width="5" height="61" rx="2" fill="{ACCENT}"/>',
            f'<text x="55" y="50" font-size="13" font-weight="700" letter-spacing="2" fill="{ACCENT}">VISIONX / API ENGINEERING</text>',
            f'<text x="55" y="85" font-size="30" font-weight="700" fill="{INK}">{escape(title)}</text>',
            f'<text x="55" y="115" font-size="17" fill="{MUTED}">{escape(subtitle)}</text>',
        ]

    def node(self, id, x, y, w, lines, kind="normal"):
        self.nodes[id] = (x, y, w, 70, lines, kind)

    def edge(self, a, b, label="", via=None, side="down", labelpos=None):
        x, y, w, h, *_ = self.nodes[a]
        X, Y, W, H, *_ = self.nodes[b]
        if side == "right":
            start = (x + w, y + h / 2)
            end = (X, Y + H / 2)
        elif side == "left":
            start = (x, y + h / 2)
            end = (X + W, Y + H / 2)
        else:
            start = (x + w / 2, y + h)
            end = (X + W / 2, Y)
        pts = [start] + (via or []) + [end]
        d = "M " + " L ".join(f"{a},{b}" for a, b in pts)
        self.edges.append(
            f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="2" stroke-linejoin="round" marker-end="url(#arrow)"/>'
        )
        if label:
            lx, ly = labelpos or ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
            width = len(label) * 9 + 18
            self.edges.append(
                f'<rect x="{lx - width / 2}" y="{ly - 12}" width="{width}" height="24" rx="5" fill="{BG}"/><text x="{lx}" y="{ly + 6}" text-anchor="middle" font-size="17" fill="{MUTED}">{escape(label)}</text>'
            )

    def save(self):
        self.parts += self.edges
        for id, (x, y, w, h, lines, kind) in self.nodes.items():
            fill, stroke = (
                ("#e6f3f3", ACCENT)
                if kind == "accent"
                else (("#fff1eb", "#a64a21") if kind == "error" else ("#ffffff", "#75869b"))
            )
            self.parts.append(
                f'<g id="node-{id}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            )
            for i, line in enumerate(lines):
                yy = y + h / 2 + (i - (len(lines) - 1) / 2) * 24 + 7
                self.parts.append(
                    f'<text x="{x + w / 2}" y="{yy}" text-anchor="middle" font-size="20" font-weight="{600 if i == 0 else 400}" fill="{INK}">{escape(line)}</text>'
                )
            self.parts.append("</g>")
        self.parts.append(
            f'<path d="M36 {self.h - 45} H924" stroke="#d4dce6"/><text x="36" y="{self.h - 20}" font-size="13" fill="{MUTED}">VISIONX</text><text x="924" y="{self.h - 20}" text-anchor="end" font-size="13" fill="{MUTED}">{escape(self.name)} / schematic</text></g></svg>'
        )
        (ROOT / (self.name + ".svg")).write_text("\n".join(self.parts))


a = Diagram(
    "architecture", "Runtime architecture", "From the browser to the verified model bundle.", 1060
)
for id, y, lines in [
    ("u", 160, ["Browser"]),
    ("d", 280, ["Streamlit dashboard"]),
    ("c", 400, ["Caddy", "TLS and body limit"]),
    ("a", 520, ["FastAPI", "private Docker network"]),
    ("r", 640, ["Rate limiter and inference guard"]),
    ("m", 760, ["PyTorch inference"]),
    ("b", 880, ["Verified model bundle"]),
]:
    a.node(id, 245, y, 470, lines, "accent" if id == "b" else "normal")
a.node("o", 35, 270, 185, ["Availability", "monitor"])
for s, t, l in [
    ("u", "d", "UI"),
    ("d", "c", "HTTPS"),
    ("c", "a", "internal HTTP"),
    ("a", "r", ""),
    ("r", "m", "validated upload"),
    ("m", "b", "weights"),
]:
    a.edge(s, t, l)
a.edge("o", "c", "health", [(127.5, 435)], "right", (178, 435))
# Leave monitor through its bottom, then enter Caddy from the left.
# Replace its route to avoid the dashboard.
a.edges[-2] = (
    f'<path d="M127.5 340 V435 H245" fill="none" stroke="{LINE}" stroke-width="2" marker-end="url(#arrow)"/>'
)
a.save()

a = Diagram(
    "deployment",
    "Deployment pipeline",
    "Verified source and model artifacts → deployment → public health check.",
    1280,
)
for id, y, lines in [
    ("g", 160, ["GitHub Actions"]),
    ("ci", 280, ["Ruff CI"]),
    ("s", 400, ["SSH with host verification"]),
    ("v", 520, ["Lock and checkout exact commit"]),
    ("b", 640, ["Build API image"]),
    ("u", 760, ["Compose up and wait"]),
    ("c", 880, ["Validate and reload Caddy"]),
    ("h", 1000, ["Public HTTPS health check"]),
]:
    a.node(id, 70, y, 440, lines, "accent" if id == "h" else "normal")
a.node("hf", 610, 640, 290, ["Hugging Face archive"])
a.node("f", 610, 1120, 290, ["Report failure", "manual recovery"], "error")
for s, t, l in [
    ("g", "ci", ""),
    ("ci", "s", "pass"),
    ("s", "v", ""),
    ("v", "b", ""),
    ("b", "u", ""),
    ("u", "c", "healthy"),
    ("c", "h", ""),
]:
    a.edge(s, t, l)
a.edge("hf", "b", "SHA-256", side="left", labelpos=(560, 650))
a.edge("u", "f", "failure", [(755, 795)], side="right", labelpos=(580, 795))
# Finish the failure path at the top of the recovery card.
a.edges[-2] = (
    f'<path d="M510 795 H755 V1120" fill="none" stroke="{LINE}" stroke-width="2" marker-end="url(#arrow)"/>'
)
a.edge(
    "h", "f", "failure", [(650, 1035), (650, 1100), (700, 1100)], side="right", labelpos=(578, 1035)
)
a.edges[-2] = (
    f'<path d="M510 1035 H650 V1100 H700 V1120" fill="none" stroke="{LINE}" stroke-width="2" marker-end="url(#arrow)"/>'
)
a.save()

a = Diagram(
    "inference",
    "Model inference",
    "Ensemble aggregation, calibration and prediction response.",
    1170,
)
a.node("i", 245, 160, 470, ["Validated image"])
a.node("p", 245, 280, 470, ["Configured preprocessing"])
a.node("d", 70, 420, 360, ["DenseNet models"])
a.node("e", 530, 420, 360, ["EfficientNet models"])
a.node("a", 245, 560, 470, ["Average within each architecture"])
a.node("b", 245, 680, 470, ["Average architecture scores"])
a.node("t", 245, 800, 470, ["Per-label temperature calibration"])
a.node("f", 70, 940, 360, ["Compare finding thresholds"])
a.node("g", 530, 940, 360, ["Grad-CAM", "first DenseNet"])
a.node("r", 245, 1060, 470, ["Prediction response"], "accent")
a.h = 1210
a.parts[0] = a.parts[0].replace("1170", "1210")
a.parts[4] = a.parts[4].replace("1170", "1210")
a.edge("i", "p")
a.edge("p", "d", "optional TTA", [(480, 380), (250, 380)], labelpos=(250, 383))
a.edge("p", "e", "optional TTA", [(480, 380), (710, 380)], labelpos=(710, 383))
a.edge("d", "a", via=[(250, 525), (480, 525)])
a.edge("e", "a", via=[(710, 525), (480, 525)])
a.edge("a", "b")
a.edge("b", "t")
a.edge("t", "f", via=[(480, 905), (250, 905)])
a.edge("t", "g", "top label", [(480, 905), (710, 905)], labelpos=(710, 905))
a.edge("f", "r", via=[(250, 1035), (480, 1035)])
a.edge("g", "r", via=[(710, 1035), (480, 1035)])
a.save()

a = Diagram(
    "request-protection",
    "Request protection",
    "Admission checks, upload validation and shared-slot release.",
    990,
)
for id, y, lines in [
    ("c", 160, ["Caddy body limit"]),
    ("r", 300, ["Endpoint rate limiter"]),
    ("g", 440, ["Shared inference slot"]),
    ("v", 580, ["Parse and validate upload"]),
    ("i", 720, ["Inference and response"]),
    ("s", 840, ["Release slot"]),
]:
    a.node(id, 70, y, 420, lines, "accent" if id == "s" else "normal")
for id, y, lines in [
    ("x", 300, ["429", "Retry-After"]),
    ("y", 440, ["503", "Retry-After"]),
    ("z", 580, ["400 / 413 / 415 / 422"]),
]:
    a.node(id, 650, y, 265, lines, "error")
for s, t, l in [
    ("c", "r", "forward"),
    ("r", "g", "allowed"),
    ("g", "v", "acquired"),
    ("v", "i", "valid"),
    ("i", "s", ""),
]:
    a.edge(s, t, l)
for s, t, l in [("r", "x", "exhausted"), ("g", "y", "busy"), ("v", "z", "invalid")]:
    a.edge(s, t, l, side="right")
a.edge("z", "s", via=[(782.5, 805), (280, 805)])
a.save()
