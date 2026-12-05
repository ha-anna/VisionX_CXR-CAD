"""Check a running VisionX API with the real model and measure how long a prediction takes.

Usage:
    python scripts/smoke_check.py --api http://localhost:8000 --image path/to/xray.png

Run it once, restart the API, and run it again: the scores must match.
"""

import argparse
import base64
import io
import statistics
import sys
import time

import requests
from PIL import Image

LABEL_COUNT = 14


def post(api, path, data, name, mime, **params):
    started = time.perf_counter()
    response = requests.post(
        f"{api}{path}", files={"file": (name, data, mime)}, params=params, timeout=180
    )
    return response, (time.perf_counter() - started) * 1000


def as_jpeg(png):
    buffer = io.BytesIO()
    Image.open(io.BytesIO(png)).convert("L").save(buffer, format="JPEG", quality=95)
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--image", required=True, help="A PNG chest X-ray")
    parser.add_argument("--runs", type=int, default=10, help="Predictions to time")
    args = parser.parse_args()
    api = args.api.rstrip("/")
    png = open(args.image, "rb").read()
    results = []

    def check(name, passed, detail=""):
        results.append(passed)
        print(f"{'PASS' if passed else 'FAIL'}  {name}{'  ' + detail if detail else ''}")

    health = requests.get(f"{api}/health", timeout=30)
    check("/health answers", health.ok and health.json().get("model_loaded") is True)

    response, first_ms = post(api, "/predict", png, "xray.png", "image/png")
    body = response.json() if response.ok else {}
    scores = body.get("scores", {})
    check("PNG prediction", response.ok and len(scores) == LABEL_COUNT, body.get("model_version"))
    try:
        heatmap = Image.open(io.BytesIO(base64.b64decode(body["heatmap_base64"], validate=True)))
        size = Image.open(io.BytesIO(png)).size
        check("Grad-CAM image decodes", heatmap.size == size, f"{heatmap.size}")
    except (KeyError, TypeError, ValueError, OSError):
        check("Grad-CAM image decodes", False)

    response, _ = post(api, "/predict", as_jpeg(png), "xray.jpg", "image/jpeg")
    check("JPEG prediction", response.ok and len(response.json()["scores"]) == LABEL_COUNT)

    top = body.get("top1", {}).get("name", "Effusion")
    response, gradcam_ms = post(api, "/gradcam", png, "xray.png", "image/png", disease=top)
    check("Grad-CAM for one finding", response.ok and response.json()["disease"] == top)

    response, _ = post(api, "/predict", b"not an image", "notes.txt", "text/plain")
    check("Bad file is refused", response.status_code in {400, 415}, str(response.status_code))

    times, same = [], True
    for _ in range(args.runs):
        response, ms = post(api, "/predict", png, "xray.png", "image/png")
        times.append(ms)
        same = same and response.ok and response.json()["scores"] == scores
    check(f"{args.runs} repeated predictions give the same scores", same)

    times.sort()
    p95 = times[min(len(times) - 1, round(0.95 * (len(times) - 1)))]
    print(
        f"\nTime per /predict (scores + Grad-CAM), {args.runs} runs: "
        f"median {statistics.median(times):.0f} ms, 95th percentile {p95:.0f} ms, "
        f"first request {first_ms:.0f} ms. One extra /gradcam: {gradcam_ms:.0f} ms."
    )
    print("Scores for comparing after a restart:")
    for name, score in sorted(scores.items()):
        print(f"  {name:<20} {score:.6f}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
