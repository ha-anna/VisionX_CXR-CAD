MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_FORMATS = {"PNG", "JPEG"}
MAX_IMAGE_WIDTH = 8192
MAX_IMAGE_HEIGHT = 8192
MAX_IMAGE_PIXELS = 16_000_000

# Rate limiting
RATE_LIMIT_WINDOW_SECONDS = 60

RATE_LIMITS = {
    "/predict": 10,
    "/gradcam": 40,
}

# Inference capacity
MAX_CONCURRENT_INFERENCES = 1
# Upload decoding (PNG/JPEG load, DICOM conversion) runs in worker threads; this caps how many
# decode at once, and so the memory they use together.
MAX_CONCURRENT_DECODES = 2
INFERENCE_QUEUE_TIMEOUT_SECONDS = 5
INFERENCE_RETRY_AFTER_SECONDS = 10
