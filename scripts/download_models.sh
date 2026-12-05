#!/usr/bin/env bash
# Download the model bundle used in production into ./models.
# Reads HF_REPO_ID, HF_REVISION, MODEL_ARCHIVE_NAME, MODEL_ARCHIVE_SHA256 and HF_TOKEN_FILE from .env.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

: "${HF_REPO_ID:?Set HF_REPO_ID in .env}"
: "${HF_REVISION:?Set HF_REVISION in .env}"
: "${MODEL_ARCHIVE_NAME:?Set MODEL_ARCHIVE_NAME in .env}"
: "${MODEL_ARCHIVE_SHA256:?Set MODEL_ARCHIVE_SHA256 in .env}"
: "${HF_TOKEN_FILE:?Set HF_TOKEN_FILE in .env}"

if [[ ! -r "$HF_TOKEN_FILE" ]]; then
  echo "Cannot read the Hugging Face token file: $HF_TOKEN_FILE" >&2
  exit 1
fi

archive="$(mktemp -t visionx-models.XXXXXX)"
trap 'rm -f "$archive"' EXIT

echo "Downloading ${MODEL_ARCHIVE_NAME} from ${HF_REPO_ID}@${HF_REVISION}..."
curl --fail --show-error --location --retry 3 \
  --header "Authorization: Bearer $(cat "$HF_TOKEN_FILE")" \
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
