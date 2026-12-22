# -*- coding: utf-8 -*-

import threading
import time
from pibooth.camera.preview import PreviewGrabber


def _grabber(fetch, process=lambda data: data):
    grabber = PreviewGrabber(fetch, process, threading.Lock())
    grabber.start()
    return grabber


def test_images_are_fetched_in_background():
    counter = iter(range(10 ** 6))
    grabber = _grabber(lambda: next(counter), lambda data: 'image{}'.format(data))
    try:
        frame1, image1 = grabber.get()
        frame2, image2 = grabber.get(frame1)
        assert frame2 > frame1
        assert image1.startswith('image') and image2 != image1
    finally:
        grabber.stop()
    assert not grabber.is_alive()


def test_get_waits_for_a_newer_image():
    def slow_fetch():
        time.sleep(0.05)
        return 'data'
    grabber = _grabber(slow_fetch)
    try:
        frame, _ = grabber.get()
        start = time.time()
        newer, _ = grabber.get(frame)
        assert newer == frame + 1
        assert time.time() - start < 1
    finally:
        grabber.stop()


def test_failure_is_reported():
    def broken_fetch():
        raise IOError("USB disconnected")
    grabber = _grabber(broken_fetch)
    frame, image = grabber.get(timeout=2)
    assert image is None and frame == 0
    assert isinstance(grabber.error, IOError)
    grabber.stop()


def test_camera_lock_is_respected():
    lock = threading.Lock()
    grabber = PreviewGrabber(lambda: 'data', lambda data: data, lock)
    with lock:
        grabber.start()
        frame, _ = grabber.get(timeout=0.2)
        assert frame == 0, "No image shall be fetched while the camera is used elsewhere"
    assert grabber.get(timeout=2)[0] > 0
    grabber.stop()


# --- gPhoto2 camera with a simulated DSLR -------------------------------------

import io  # noqa: E402
import pygame  # noqa: E402
from PIL import Image  # noqa: E402
from pibooth.camera.gphoto import GpCamera  # noqa: E402


class _CameraFile(object):

    def __init__(self, data):
        self._data = data

    def get_data_and_size(self):
        return self._data


class FakeDslr(object):

    """Simulated gPhoto2 camera: a preview takes 20 ms on the USB bus."""

    def __init__(self):
        buf = io.BytesIO()
        Image.new('RGB', (640, 424), (200, 30, 30)).save(buf, 'JPEG')
        self._jpeg = buf.getvalue()
        self.previews = 0
        self.in_use = threading.Lock()

    def capture_preview(self):
        assert self.in_use.acquire(blocking=False), "Camera accessed by two threads at once"
        try:
            time.sleep(0.02)
            self.previews += 1
            return _CameraFile(self._jpeg)
        finally:
            self.in_use.release()


class FakeWindow(object):

    def __init__(self):
        self.shown = []

    def get_rect(self, absolute=False):
        return pygame.Rect(0, 0, 800, 480)

    def show_image(self, image):
        self.shown.append(image)


def _dslr(threaded):
    dslr = FakeDslr()
    cam = GpCamera(dslr)
    cam.resolution = (1934, 2464)
    cam.preview_threaded = threaded
    return cam, dslr


def test_dslr_preview_in_background():
    cam, dslr = _dslr(threaded=True)
    win = FakeWindow()
    cam.preview(win)
    try:
        assert cam._grabber is not None and cam._grabber.is_alive()
        images = [cam._get_preview_image() for _ in range(5)]
        rect = cam.get_rect()
        assert all(image.size[0] >= rect.width and image.size[1] >= rect.height for image in images)
    finally:
        cam.stop_preview()
    assert cam._grabber is None
    assert dslr.previews >= 5


def test_dslr_preview_falls_back_to_the_display_loop_on_failure():
    cam, dslr = _dslr(threaded=True)
    calls = {'count': 0}
    original = dslr.capture_preview

    def failing_once():
        calls['count'] += 1
        if calls['count'] == 2:  # The first background fetch fails
            raise IOError("USB hiccup")
        return original()

    dslr.capture_preview = failing_once
    win = FakeWindow()
    cam._window = win
    cam.preview_flip = True
    cam._start_grabber()
    image = cam._get_preview_image()
    assert image is not None
    assert not cam.preview_threaded and cam._grabber is None
    cam.stop_preview()


def test_dslr_preview_without_thread():
    cam, dslr = _dslr(threaded=False)
    cam.preview(FakeWindow())
    assert cam._grabber is None
    cam._get_preview_image()
    cam.stop_preview()
    assert dslr.previews == 2
