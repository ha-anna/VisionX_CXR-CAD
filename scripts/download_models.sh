#!/usr/bin/env bash
# Download the model bundle used in production into ./models.
# Values in .env override the defaults below, which are the deployed release (the same as the
# Dockerfile's). The repository is public, so HF_TOKEN_FILE is optional.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

HF_REPO_ID="${HF_REPO_ID:-visionx-cxr-cad/visionx-ensemble}"
HF_REVISION="${HF_REVISION:-385700e7b95439a4cc7bea437224104a68fb82a4}"
MODEL_ARCHIVE_NAME="${MODEL_ARCHIVE_NAME:-visionx-ensemble-2026-11-23.tar.gz}"
MODEL_ARCHIVE_SHA256="${MODEL_ARCHIVE_SHA256:-50704ce4336c111abfc8368a1bdb1ef09605518dd637a5b15a1581e01ad4b6cf}"

auth=()
if [[ -n "${HF_TOKEN_FILE:-}" ]]; then
  if [[ ! -r "$HF_TOKEN_FILE" ]]; then
    echo "Cannot read the Hugging Face token file: $HF_TOKEN_FILE" >&2
    exit 1
  fi
  auth=(--header "Authorization: Bearer $(cat "$HF_TOKEN_FILE")")
fi

archive="$(mktemp -t visionx-models.XXXXXX)"
trap 'rm -f "$archive"' EXIT

echo "Downloading ${MODEL_ARCHIVE_NAME} from ${HF_REPO_ID}@${HF_REVISION}..."
curl --fail --show-error --location --retry 3 ${auth[@]+"${auth[@]}"} \
  --output "$archive" \
  "https://huggingface.co/${HF_REPO_ID}/resolve/${HF_REVISION}/${MODEL_ARCHIVE_NAME}"

if command -v sha256sum >/dev/null; then
  actual="$(sha256sum "$archive" | cut -d' ' -f1)"
else
  actual="$(shasum -a 256 "$archive" | cut -d' ' -f1)"   # macOS
fi

if [[ "$actual" != "$MODEL_ARCHIVE_SHA256" ]]; then
  echo "Checksum mismatch: expected ${MODEL_ARCHIVE_SHA256}, got ${actual}" >&2
  exit 1
fi

mkdir -p models
tar -xzf "$archive" -C models
echo "Done. models/ now contains:"
ls models
