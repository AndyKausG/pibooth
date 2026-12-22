# -*- coding: utf-8 -*-

"""Check of the photobooth at startup: camera, flash (test capture),
printer, paper, disk and clock. The problems are shown on the screen and
written in the log, so that they are found before the first guest.
"""

import time
import shutil
from datetime import datetime

import pygame

import pibooth
from pibooth.language import get_translated_text
from pibooth.layouts import tone
from pibooth.utils import LOGGER

MIN_FREE_GB = 2
MIN_YEAR = 2025


class Check(object):

    """Result of a check.
    """

    def __init__(self, name, ok, message=''):
        self.name = name
        self.ok = ok
        self.message = message

    def __repr__(self):
        return "Check({}, {}, {!r})".format(self.name, 'ok' if self.ok else 'FAILED', self.message)


def _text(key, *args):
    text = get_translated_text(key) or key
    return text.format(*args) if args else text


def has_flash_camera(camera):
    """Return True if the captures are taken by a DSLR (gPhoto2), the one
    triggering the flash.
    """
    name = camera.__class__.__name__
    return name.startswith('Gp') or name.startswith('Hybrid')


def check_camera(cfg, app):
    camera = getattr(app, 'camera', None)
    if camera is None:
        return Check('camera', False, _text('selftest_camera'))
    return Check('camera', True, camera.__class__.__name__)


def check_flash(cfg, app):
    """Take a test capture: a black picture means that the flash did not
    fire (battery, standby, radio trigger).
    """
    if not cfg.getboolean('GENERAL', 'selftest_capture') or not has_flash_camera(app.camera):
        return None
    try:
        app.camera.capture()
        captures = app.camera.get_captures()
    except Exception as ex:  # pylint: disable=broad-except
        LOGGER.warning("Test capture failed: %s", ex)
        return Check('flash', False, _text('selftest_capture'))
    if not captures or tone.is_dark(captures[0]):
        return Check('flash', False, _text('selftest_flash'))
    return Check('flash', True)


def check_printer(cfg, app):
    if cfg.printing_mode() == 'off':
        return None  # No printing wanted
    if not app.printer.is_installed():
        if cfg.auto_print_count() in (0, '0') and cfg.print_view_delay() <= 0:
            return None  # No printing wanted
        return Check('printer', False, _text('selftest_printer'))
    ok, message = app.printer.get_state()
    if not ok:
        return Check('printer', False, _text('selftest_printer_error', message))
    return Check('printer', True, app.printer.name)


def check_paper(cfg, app):
    if not app.printer.is_installed() or cfg.printing_mode() == 'off':
        return None
    left = app.count.paper_left
    if left <= cfg.getint('PRINTER', 'paper_warning'):
        return Check('paper', False, _text('selftest_paper', left))
    return Check('paper', True, str(left))


def check_disk(cfg, app):
    lowest = None
    for directory in cfg.gettuple('GENERAL', 'directory', 'path'):
        try:
            free = shutil.disk_usage(directory).free / 1024 ** 3
        except OSError:
            continue
        lowest = free if lowest is None else min(lowest, free)
    if lowest is not None and lowest < MIN_FREE_GB:
        return Check('disk', False, _text('selftest_disk', "{:.1f}".format(lowest)))
    return Check('disk', True)


def check_clock(cfg, app):
    """Without network time and real time clock, the clock of the Raspberry
    Pi starts at the last shutdown: the dates of the pictures are wrong.
    """
    now = datetime.now()
    if now.year < MIN_YEAR:
        return Check('clock', False, _text('selftest_clock', now.strftime('%d.%m.%Y %H:%M')))
    return Check('clock', True)


CHECKS = (check_camera, check_printer, check_paper, check_disk, check_clock, check_flash)


def run_checks(cfg, app):
    """Return the list of the checks results.
    """
    results = []
    for check in CHECKS:
        try:
            result = check(cfg, app)
        except Exception as ex:  # pylint: disable=broad-except
            LOGGER.warning("Self test '%s' failed: %s", check.__name__, ex)
            continue
        if result is not None:
            results.append(result)
    return results


class SelfTestPlugin(object):

    """Plugin to check the photobooth at startup.
    """

    name = 'pibooth-core:selftest'

    def __init__(self, plugin_manager):
        self._pm = plugin_manager

    @pibooth.hookimpl(trylast=True)
    def pibooth_startup(self, cfg, app):
        app.selftest = []
        if not cfg.getboolean('GENERAL', 'selftest'):
            return
        app.selftest = run_checks(cfg, app)
        problems = [check for check in app.selftest if not check.ok]
        for check in app.selftest:
            if check.ok:
                LOGGER.info("Self test '%s': ok %s", check.name, check.message)
            else:
                LOGGER.warning("Self test '%s': %s", check.name, check.message)

        app._window.show_selftest([check.message for check in problems])  # pylint: disable=protected-access
        # Shown longer when there is a problem, a touch closes it
        wait(10 if problems else 2)


def wait(seconds):
    """Keep the screen shown, return earlier on a touch or a key.
    """
    end = time.time() + seconds
    while time.time() < end:
        for event in pygame.event.get():
            if event.type in (pygame.MOUSEBUTTONUP, pygame.FINGERUP, pygame.KEYDOWN):
                return
        time.sleep(0.05)
