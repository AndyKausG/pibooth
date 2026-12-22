# -*- coding: utf-8 -*-

from datetime import datetime
from PIL import Image
from pibooth import language
from pibooth.counters import Counters
from pibooth.plugins import create_plugin_manager, selftest_plugin
from pibooth.config.parser import PiConfigParser


class GpCameraMock(object):

    def __init__(self, color):
        self.color = color
        self.captures = []

    def capture(self, effect=None):
        self.captures.append(Image.new('RGB', (64, 48), self.color))

    def get_captures(self):
        captures, self.captures = self.captures, []
        return captures


class PrinterMock(object):

    def __init__(self, installed=True, state=(True, '')):
        self.installed = installed
        self.state = state
        self.name = 'selphy'

    def is_installed(self):
        return self.installed

    def get_state(self):
        return self.state


class AppMock(object):

    def __init__(self, tmpdir, camera=None, printer=None, paper_left=54):
        self.camera = camera
        self.printer = printer or PrinterMock()
        self.count = Counters(str(tmpdir.join('counters.json')), paper_left=paper_left)


def make_cfg(tmpdir):
    pm = create_plugin_manager()
    cfg = PiConfigParser(str(tmpdir.join('pibooth.cfg')), pm)
    language.init(str(tmpdir.join('translations.cfg')))
    cfg.set('GENERAL', 'directory', str(tmpdir))
    return cfg


def names(results, ok=None):
    return [r.name for r in results if ok is None or r.ok == ok]


def test_all_ok(tmpdir):
    cfg = make_cfg(tmpdir)
    results = selftest_plugin.run_checks(cfg, AppMock(tmpdir, GpCameraMock((200, 180, 160))))
    assert names(results, ok=False) == []
    assert {'camera', 'printer', 'paper', 'disk', 'clock', 'flash'} <= set(names(results))


def test_flash_not_fired(tmpdir):
    cfg = make_cfg(tmpdir)
    results = selftest_plugin.run_checks(cfg, AppMock(tmpdir, GpCameraMock((3, 3, 3))))
    assert names(results, ok=False) == ['flash']


def test_no_test_capture_without_dslr(tmpdir):
    class SimulatedCamera(GpCameraMock):
        pass
    cfg = make_cfg(tmpdir)
    assert 'flash' not in names(selftest_plugin.run_checks(cfg, AppMock(tmpdir, SimulatedCamera((0, 0, 0)))))


def test_printer_error_and_paper_low(tmpdir):
    cfg = make_cfg(tmpdir)
    app = AppMock(tmpdir, GpCameraMock((200, 200, 200)), PrinterMock(state=(False, 'No paper')), paper_left=4)
    results = selftest_plugin.run_checks(cfg, app)
    assert names(results, ok=False) == ['printer', 'paper']
    assert 'No paper' in results[1].message


def test_printing_off_skips_the_printer(tmpdir):
    cfg = make_cfg(tmpdir)
    cfg.set('EVENT', 'printing', 'off')
    app = AppMock(tmpdir, GpCameraMock((200, 200, 200)), PrinterMock(installed=False), paper_left=0)
    assert not {'printer', 'paper'} & set(names(selftest_plugin.run_checks(cfg, app)))


def test_wrong_clock(tmpdir, monkeypatch):
    class OldDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2020, 1, 1, 0, 5)
    monkeypatch.setattr(selftest_plugin, 'datetime', OldDatetime)
    cfg = make_cfg(tmpdir)
    results = selftest_plugin.run_checks(cfg, AppMock(tmpdir))
    assert 'clock' in names(results, ok=False)


def test_printing_modes(tmpdir):
    cfg = make_cfg(tmpdir)
    expected = (cfg.gettyped('PRINTER', 'auto_print'), cfg.getfloat('PRINTER', 'printer_delay'))
    assert (cfg.auto_print_count(), cfg.print_view_delay()) == expected
    cfg.set('EVENT', 'printing', 'auto')
    assert (cfg.auto_print_count(), cfg.print_view_delay()) == (1, 0)
    cfg.set('EVENT', 'printing', 'ask')
    assert cfg.auto_print_count() == 0 and cfg.print_view_delay() > 0
    cfg.set('EVENT', 'printing', 'off')
    assert (cfg.auto_print_count(), cfg.print_view_delay()) == (0, 0)


def test_event_style_turns_the_session_mode_on(tmpdir):
    cfg = make_cfg(tmpdir)
    assert not cfg.is_session_mode()
    cfg.set('EVENT', 'style', 'hochzeit')
    assert cfg.is_session_mode() and cfg.event_style() == 'hochzeit'
