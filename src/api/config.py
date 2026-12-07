MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_FORMATS = {"PNG", "JPEG"}
MAX_IMAGE_WIDTH = 8192
MAX_IMAGE_HEIGHT = 8192
MAX_IMAGE_PIXELS = 16_000_000

# Rate limiting
RATE_LIMIT_WINDOW_SECONDS = 60

RATE_LIMITS = {
    "/predict": 10,
    # Grad-CAM is the expensive part (about 1.2 s on the VPS). /predict with its default
    # heatmap also runs one, so it counts against this limit too. One client can then keep
    # the single inference slot busy for about half of each minute at most, not all of it.
    "/gradcam": 20,
}

# Inference capacity
MAX_CONCURRENT_INFERENCES = 1
# Upload decoding (PNG/JPEG load, DICOM conversion) runs in worker threads; this caps how many
# decode at once, and so the memory they use together.
MAX_CONCURRENT_DECODES = 2

# Images kept after /predict so /gradcam can use them by ID (at most 10 MB each).
IMAGE_CACHE_ITEMS = 16
IMAGE_CACHE_SECONDS = 15 * 60
INFERENCE_QUEUE_TIMEOUT_SECONDS = 5
INFERENCE_RETRY_AFTER_SECONDS = 10
