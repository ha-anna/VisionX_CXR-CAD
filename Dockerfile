# syntax=docker/dockerfile:1

FROM python:3.11 AS dev

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

# Install dependencies before copying application code.
COPY requirements.txt ./
COPY requirements/ requirements/

ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir \
        --index-url "${TORCH_INDEX_URL}" \
        torch==2.14.1 torchvision==0.29.1 \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check


FROM dev AS production

# Use a Hugging Face commit hash for a reproducible model version.
# The defaults are the deployed release; production passes its own values from .env.
ARG HF_REPO_ID=visionx-cxr-cad/visionx-ensemble
ARG HF_REVISION=385700e7b95439a4cc7bea437224104a68fb82a4
ARG MODEL_ARCHIVE_NAME=visionx-ensemble-2026-11-23.tar.gz
ARG MODEL_ARCHIVE_SHA256=50704ce4336c111abfc8368a1bdb1ef09605518dd637a5b15a1581e01ad4b6cf
ARG MODEL_BUNDLE_DIR=/workspace/models/2026_11_23_ensemble

# Download and verify models before copying application code.
# The model repository is public, so no token is needed. A token can still be
# supplied through the optional BuildKit secret hf_token, for a private copy.
RUN --mount=type=secret,id=hf_token,required=false \
    set -eu; \
    : "${HF_REPO_ID:?HF_REPO_ID is required}"; \
    : "${HF_REVISION:?HF_REVISION is required}"; \
    : "${MODEL_ARCHIVE_NAME:?MODEL_ARCHIVE_NAME is required}"; \
    : "${MODEL_ARCHIVE_SHA256:?MODEL_ARCHIVE_SHA256 is required}"; \
    : "${MODEL_BUNDLE_DIR:?MODEL_BUNDLE_DIR is required}"; \
    case "${MODEL_BUNDLE_DIR}" in \
        /workspace/models/*) ;; \
        *) echo "MODEL_BUNDLE_DIR must be under /workspace/models/" >&2; exit 1 ;; \
    esac; \
    set --; \
    if [ -s /run/secrets/hf_token ]; then \
        set -- --header "Authorization: Bearer $(cat /run/secrets/hf_token)"; \
    fi; \
    curl --fail --silent --show-error --location --retry 3 "$@" \
        --output /tmp/visionx-ensemble.tar.gz \
        "https://huggingface.co/${HF_REPO_ID}/resolve/${HF_REVISION}/${MODEL_ARCHIVE_NAME}"; \
    printf '%s  %s\n' \
        "${MODEL_ARCHIVE_SHA256}" \
        /tmp/visionx-ensemble.tar.gz \
        | sha256sum -c -; \
    mkdir -p /workspace/models; \
    tar -xzf /tmp/visionx-ensemble.tar.gz -C /workspace/models; \
    test -f "${MODEL_BUNDLE_DIR}/inference_config.json"; \
    rm /tmp/visionx-ensemble.tar.gz

# Preserve the verified model path for API startup.
ENV MODEL_BUNDLE_DIR=${MODEL_BUNDLE_DIR}

# Source changes invalidate this layer, not the model download above.
COPY . .

# Create a restricted runtime user.
RUN groupadd --gid 10001 visionx \
    && useradd --uid 10001 --gid 10001 \
        --create-home --shell /usr/sbin/nologin visionx \
    && chgrp -R visionx /workspace/models \
    && chmod -R g+rX /workspace/models

USER visionx

EXPOSE 8000

# Trust X-Forwarded-For only from Docker's private networks, where Caddy runs. Clients that reach
# the port directly cannot choose their IP, and so cannot get fresh rate-limit quotas.
# Override in compose if Docker uses another address pool on the host.
ENV FORWARDED_ALLOW_IPS="172.16.0.0/12,192.168.0.0/16"

# Exactly one worker: rate limits, the uptime cache and the single inference slot live in this
# process, so more workers would multiply every limit and the model's memory.
# tests/test_deploy_config.py checks both settings.
CMD ["python", "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
