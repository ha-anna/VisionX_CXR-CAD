from src.api.image_cache import ImageCache


def cache(max_items=3, ttl=60.0):
    now = [1000.0]
    return ImageCache(max_items, ttl, clock=lambda: now[0]), now


def test_an_added_image_can_be_read_back_by_its_id():
    images, _ = cache()
    image_id = images.add(b"png")

    assert images.get(image_id) == b"png"
    assert images.get("unknown") is None


def test_ids_are_random_even_for_the_same_image():
    images, _ = cache()

    assert images.add(b"png") != images.add(b"png")


def test_images_expire():
    images, now = cache(ttl=60.0)
    image_id = images.add(b"png")

    now[0] += 59
    assert images.get(image_id) == b"png"
    now[0] += 1
    assert images.get(image_id) is None


def test_the_least_recently_used_image_is_dropped_first():
    images, _ = cache(max_items=2)
    first, second = images.add(b"1"), images.add(b"2")
    images.get(first)  # used again, so the second one is now the oldest

    images.add(b"3")

    assert images.get(first) == b"1"
    assert images.get(second) is None
