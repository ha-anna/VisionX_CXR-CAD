"""Recently analyzed images, so /gradcam can refer to an image by ID instead of a new upload.

Each Grad-CAM click used to upload the whole X-ray again (up to 10 MB), which made most of the
response time the upload from the dashboard host. IDs are random, so they cannot be guessed and
do not reveal whether two users sent the same image. Images are kept in memory only: a restart
forgets them, and clients then upload the file again.
"""

import secrets
import time
from collections import OrderedDict
from collections.abc import Callable


class ImageCache:
    """A small least-recently-used store of validated upload bytes with an expiry time.

    Used only from the event loop, so it needs no lock.
    """

    def __init__(
        self, max_items: int, ttl_seconds: float, clock: Callable[[], float] = time.monotonic
    ):
        self.max_items = max_items
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self.items: OrderedDict[str, tuple[float, bytes]] = OrderedDict()

    def add(self, data: bytes) -> str:
        self.forget_expired()
        image_id = secrets.token_urlsafe(16)
        self.items[image_id] = (self.clock(), data)
        while len(self.items) > self.max_items:
            self.items.popitem(last=False)
        return image_id

    def get(self, image_id: str) -> bytes | None:
        self.forget_expired()
        item = self.items.get(image_id)
        if item is None:
            return None
        self.items.move_to_end(image_id)
        return item[1]

    def forget_expired(self) -> None:
        now = self.clock()
        expired = [key for key, (added, _) in self.items.items() if now - added >= self.ttl_seconds]
        for image_id in expired:
            del self.items[image_id]
