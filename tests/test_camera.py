# -*- coding: utf-8 -*-

import os
import pytest


@pytest.mark.skipif("CAM_VIDEODRIVER" in os.environ, reason="No camera")
def test_rpi2_capture(camera_rpi2):
    camera_rpi2.capture()
    assert camera_rpi2.get_captures()


@pytest.mark.skipif("CAM_VIDEODRIVER" in os.environ, reason="No camera")
def test_cv_capture(camera_cv):
    camera_cv.capture()
    assert camera_cv.get_captures()


@pytest.mark.skipif("CAM_VIDEODRIVER" in os.environ, reason="No camera")
def test_gp_capture(camera_gp):
    camera_gp.capture()
    assert camera_gp.get_captures()


@pytest.mark.skipif("CAM_VIDEODRIVER" in os.environ, reason="No camera")
def test_hybrid_rpi2_capture(camera_rpi2_gp):
    camera_rpi2_gp.capture()
    assert camera_rpi2_gp.get_captures()


@pytest.mark.skipif("CAM_VIDEODRIVER" in os.environ, reason="No camera")
def test_hybridc_capture(camera_cv_gp):
    camera_cv_gp.capture()
    assert camera_cv_gp.get_captures()


def test_overlay_in_theme_color():
    from pibooth.camera.base import BaseCamera
    cam = BaseCamera(None)
    cam.overlay_color = (255, 229, 0)
    cam.overlay_alpha = 230
    overlay = cam.build_overlay((200, 200), '3', 60)
    colors = {pixel for pixel in overlay.getdata() if pixel[3]}
    assert (255, 229, 0, 230) in colors
