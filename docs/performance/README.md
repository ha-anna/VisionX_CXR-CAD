[English](README.md) | [한국어](README.ko.md)

# Performance benchmarks

This folder contains saved measurements of the deployed VisionX API. Each run creates a separate report so performance can be compared across deployments.

## Run a benchmark

From the repository root, set the API endpoint and the commit SHA from the successful Deploy API workflow:

```bash
export API_URL="<API endpoint>"

make benchmark-api BENCHMARK_COMMIT="<deployed commit SHA>"
```

The script saves the report automatically using a UTC timestamp and the first seven characters of the commit SHA:

```text
docs/performance/YYYY-MM-DD_HH-MM-SS_COMMIT.md
```

Existing reports are preserved. Commit the generated report with any observations needed to explain its results.

The benchmark client defaults to a local Dev Container on a Mac. If you run it elsewhere, supply an accurate description:

```bash
make benchmark-api \
  BENCHMARK_COMMIT="<deployed commit SHA>" \
  BENCHMARK_CLIENT="Describe the machine and network used for this run"
```

Make reads exported environment variables. It does not automatically load `.env`.

## What the benchmark measures

The script compares two request modes on the same deployment:

| Request | Response |
| --- | --- |
| Default `/predict` | Finding scores, threshold decisions, and the highest-scoring finding’s heatmap |
| `/predict?include_heatmap=false` | Finding scores and threshold decisions, with a null heatmap |

For each mode, the benchmark performs three warm-up requests followed by 30 measured requests using the same PNG image. Request order alternates between pairs, and requests are spaced to respect the API rate limit.

The script verifies that paired responses contain matching scores, flags, top findings, and thresholds. It checks the expected heatmap behavior and a consistent model version.

Each report includes:

- The measurement date, supplied deployment commit, API endpoint, and client description.
- The model version returned by the API and the sample image’s SHA-256 checksum.
- Median and p95 server processing and HTTP response times.
- Retry counts and prediction-consistency results.

Allow approximately 9–12 minutes on a quiet deployment.

## Understanding the timings

**Server processing time** comes from the API’s `inference_time_ms` field. Scores-only requests include upload decoding, preprocessing, ensemble scoring, calibration, and threshold decisions. Default requests also include heatmap generation and encoding.

**HTTP response time** is measured by the benchmark client and includes sending the request and receiving the response body. Network conditions and client location affect this measurement.

**Median** describes the middle measured response time. **P95** describes the 95th-percentile response time and helps show how slower requests behave.

The separate `/gradcam` request and dashboard rendering are outside the scores-only measurement. To measure the website experience, record the time from clicking Analyze until findings appear and until the automatic heatmap appears.

## Comparing reports

For a useful comparison between deployments, keep these conditions consistent:

- Sample image and checksum.
- Client machine and network location.
- Warm-up count and number of measured requests.
- Request modes and timing definitions.
- VPS hardware and background workload, as far as practical.

Record changes to CPU threads, model configuration, preprocessing, or hosting alongside the results. The deployment commit is supplied by the operator; the script verifies the model version reported by the API.

Both request modes use the same deployed scoring implementation. Their difference measures the effect of generating a heatmap within `/predict`. Comparing saved reports shows changes across deployments.

## Scope and limitations

The default benchmark repeatedly uses one image. Its results describe that sample under the recorded conditions. Use additional representative images to assess variation between inputs.

When discussing the 500 ms target, identify the exact operation measured. Model-only scoring, API server processing, HTTP response time, and time until the dashboard displays results cover different amounts of work.

For a broader comparison, benchmark another PNG sample:

```bash
make benchmark-api \
  BENCHMARK_COMMIT="<deployed commit SHA>" \
  BENCHMARK_IMAGE="path/to/another-sample.png"
```

The generated report records the selected image and its checksum.

## Korean versions

Generated reports stay in English only. They are written by the script and are mostly tables and numbers, so translating each run by hand would let the two versions drift apart. This guide has a Korean version, [README.ko.md](README.ko.md), which explains every field of a report, so Korean readers can read any report with it. When this guide changes, update `README.ko.md` in the same pull request.
