# -*- coding: utf-8 -*-

"""Face detection for the layouts (offline, OpenCV YuNet detector).

The layouts use it to keep the faces in the photo crops and to place the
speech bubbles beside the faces. Without OpenCV, no face is found and the
layouts fall back to centered crops and fixed bubbles.
"""

import os.path as osp

from pibooth.utils import LOGGER

try:
    import cv2
    import numpy
except ImportError:
    cv2 = None

DETECT_WIDTH = 640  # Photos are scaled down before detection (speed)

MODEL = osp.join(osp.dirname(osp.abspath(__file__)), 'face_detection_yunet_2023mar.onnx')
SCORE = 0.75  # Minimum confidence of a face

_DETECTOR = None
_CACHE = {}


def available():
    """Return True if the faces can be detected.
    """
    return cv2 is not None and hasattr(cv2, 'FaceDetectorYN')


def _detector():
    global _DETECTOR  # pylint: disable=global-statement
    if _DETECTOR is None:
        _DETECTOR = cv2.FaceDetectorYN.create(MODEL, '', (320, 320), SCORE)
    return _DETECTOR


def detect(image):
    """Return the faces of the PIL image as (x, y, w, h) boxes in pixels of
    the image, the biggest first. The result is cached per image.
    """
    if not available():
        return []
    # Content based key: an id may be reused by the next photo
    key = (image.size, image.convert('L').resize((16, 16)).tobytes())
    if key in _CACHE:
        return _CACHE[key]
    try:
        ratio = min(1.0, DETECT_WIDTH / image.width)
        small = image.convert('RGB')
        if ratio < 1:
            small = small.resize((int(image.width * ratio), int(image.height * ratio)))
        bgr = numpy.ascontiguousarray(numpy.asarray(small)[:, :, ::-1])
        detector = _detector()
        detector.setInputSize((small.width, small.height))
        _, found = detector.detect(bgr)
        found = [] if found is None else found
        faces = sorted((tuple(int(max(0, v) / ratio) for v in face[:4]) for face in found),
                       key=lambda f: -f[2] * f[3])
    except Exception as ex:  # pylint: disable=broad-except
        LOGGER.warning("Face detection failed: %s", ex)
        faces = []
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = faces
    return faces


def crop_box(size, target, faces):
    """Return the (x, y, w, h) box of the image of the given size having the
    aspect ratio of the target size, placed to show the faces (centered
    without faces).
    """
    width, height = size
    ratio = target[0] / target[1]
    if width / height > ratio:
        crop_w, crop_h = int(height * ratio), height
    else:
        crop_w, crop_h = width, int(width / ratio)
    center_x, center_y = width / 2, height / 2
    if faces:
        left = min(f[0] for f in faces)
        right = max(f[0] + f[2] for f in faces)
        top = min(f[1] for f in faces)
        bottom = max(f[1] + f[3] for f in faces)
        center_x = (left + right) / 2
        # Faces in the upper part of the picture, room for the bodies below
        center_y = max((top + bottom) / 2 + crop_h * 0.15, crop_h / 2)
    x = int(min(max(0, center_x - crop_w / 2), width - crop_w))
    y = int(min(max(0, center_y - crop_h / 2), height - crop_h))
    return x, y, crop_w, crop_h
