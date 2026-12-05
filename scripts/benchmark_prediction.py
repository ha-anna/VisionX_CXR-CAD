"""Benchmark two deployed /predict modes and write a Markdown report."""

import argparse
import hashlib
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


def summarize(values):
    ordered = sorted(values)
    return f"{statistics.median(values):.1f} | {ordered[math.ceil(0.95 * len(values)) - 1]:.1f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("url", "commit", "client"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--image", required=True, type=Path, help="Public demo PNG")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--runs", type=int, default=30)
    args = parser.parse_args()
    if args.out is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        short_commit = args.commit[:7]
        args.out = Path("docs/performance") / f"{timestamp}_{short_commit}.md"
    if args.runs < 1:
        parser.error("--runs must be positive")
    data = args.image.read_bytes()
    modes = ("Default (with heatmap)", "Scores only")
    server = {mode: [] for mode in modes}
    http = {mode: [] for mode in modes}
    version = None
    retries = 0
    with requests.Session() as session:
        for i in range(args.runs + 3):
            previous = None
            for mode in modes if i % 2 == 0 else reversed(modes):
                scores_only = mode == modes[1]
                for attempt in range(4):
                    start = time.perf_counter()
                    response = session.post(
                        args.url.rstrip("/") + "/predict",
                        params={"include_heatmap": "false"} if scores_only else {},
                        files={"file": (args.image.name, data, "image/png")},
                        timeout=(10, 90),
                    )
                    elapsed = (time.perf_counter() - start) * 1000
                    if (
                        response.status_code in (429, 503)
                        and "Retry-After" in response.headers
                        and attempt < 3
                    ):
                        retries += 1
                        time.sleep(int(response.headers["Retry-After"]) + 1)
                        continue
                    response.raise_for_status()
                    break
                result = response.json()
                heatmap = result["heatmap_base64"]
                if (scores_only and heatmap is not None) or (not scores_only and not heatmap):
                    raise RuntimeError(f"Unexpected heatmap response for {mode}. Check deployment.")
                version = version or result["model_version"]
                if (
                    result["model_version"] != version
                    or result["is_stub"]
                    or len(result["scores"]) != 14
                ):
                    raise RuntimeError("Unexpected model or score count.")
                signature = [
                    result[k]
                    for k in (
                        "scores",
                        "detected_diseases",
                        "top1",
                        "thresholds_applied",
                        "cutoffs",
                    )
                ]
                if previous is not None and signature != previous:
                    raise RuntimeError("Paired requests returned different predictions.")
                previous = signature
                if i >= 3:
                    server[mode].append(float(result["inference_time_ms"]))
                    http[mode].append(elapsed)
                time.sleep(7)
            print(f"Completed pair {i + 1}/{args.runs + 3}", flush=True)

    lines = [
        "# VisionX deployed prediction benchmark",
        "",
        f"Measured {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}.",
        f"Deployment commit (operator supplied): `{args.commit}`. "
        f"Model reported by API: `{version}`"
        f"Client: {args.client}. Endpoint: `{args.url.rstrip('/')}/predict`.",
        f"Sample: `{args.image.name}` (SHA-256 `{hashlib.sha256(data).hexdigest()}`).",
        "",
        f"Three warm-ups per mode, then {args.runs} measured pairs using the same PNG. "
        f"Requests were sequential; order alternated by pair. "
        f"Seven-second pause after each successful request. "
        f"Retried {retries} rate-limit or busy responses with Retry-After; retry waits excluded.",
        "",
        "| Request | Server median (ms) | Server p95 (ms) | HTTP median (ms) | HTTP p95 (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for mode in modes:
        lines.append(f"| {mode} | {summarize(server[mode])} | {summarize(http[mode])} |")
    delta = statistics.median(server[modes[0]]) - statistics.median(server[modes[1]])
    lines += [
        "",
        f"Difference in median server time (default minus scores only): **{delta:.1f} ms**.",
        "All paired responses matched on scores, flags, top finding, and thresholds.",
        "",
        "Server time is the API-reported handler duration. "
        "HTTP time includes receipt of the response body. "
        "Both modes use the same deployed scoring implementation. "
        "The separate Grad-CAM request, browser rendering, "
        "and model-only inference time are outside this comparison.",
        "",
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)

    with args.out.open("x", encoding="utf-8") as report:
        report.write("\n".join(lines))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
