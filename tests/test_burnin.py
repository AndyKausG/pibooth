# -*- coding: utf-8 -*-

"""Burn-in test of the whole application with a simulated camera: the
session mode, the states sequence and the report are checked end to end."""

import os
import pygame
import pytest
from PIL import Image
import pibooth
from pibooth import language
from pibooth.booth import PiApplication
from pibooth.camera.base import BaseCamera
from pibooth.config.parser import PiConfigParser
from pibooth.plugins import create_plugin_manager
from pibooth.plugins.burnin_plugin import BurnInPlugin


class SimulatedCamera(BaseCamera):

    """Camera producing plain images at once."""

    def __init__(self):
        super(SimulatedCamera, self).__init__(None)
        self.taken = 0

    def preview(self, window, flip=True):
        self._window = window

    def preview_countdown(self, timeout, alpha=60):
        pass

    def preview_wait(self, timeout, alpha=60):
        pass

    def stop_preview(self):
        self._window = None

    def capture(self, effect=None):
        self.taken += 1
        self._captures.append(self.taken)

    def _post_process_capture(self, capture_data):
        return Image.new('RGB', self.resolution, (40 * capture_data % 255, 80, 120))

    def quit(self):
        pass


class CameraPlugin(object):

    name = 'test:camera'

    def __init__(self):
        self.camera = SimulatedCamera()

    @pibooth.hookimpl
    def pibooth_setup_camera(self, cfg):
        return self.camera


def run_burnin(tmpdir, sessions, options=None, plugins=()):
    from pibooth.plugins import selftest_plugin
    selftest_plugin.wait = lambda seconds: None  # No pause on the self test screen
    pm = create_plugin_manager()
    cfg = PiConfigParser(str(tmpdir.join('pibooth.cfg')), pm)
    cam_plugin = CameraPlugin()
    pm.load_all_plugins([], [])
    pm.register(cam_plugin, name=cam_plugin.name)
    burnin = BurnInPlugin(pm, sessions, captures=(1, 6), pause=0.02, seed=1)
    pm.register(burnin, name=burnin.name)
    for plugin in plugins:
        pm.register(plugin)
    language.init(str(tmpdir.join('translations.cfg')))
    pm.hook.pibooth_configure(cfg=cfg)
    cfg.set('GENERAL', 'directory', str(tmpdir.join('pictures')))
    cfg.set('CAMERA', 'resolution', '(300, 200)')
    cfg.set('WINDOW', 'flash', 'False')
    cfg.set('WINDOW', 'chosen_delay', '0')
    for (section, option), value in (options or {}).items():
        cfg.set(section, option, value)
    app = PiApplication(cfg, pm)
    try:
        assert app.main_loop() == 0
    finally:
        app.buttons.close()  # Free the (mocked) GPIO for the next test
        app.leds.close()
    return app, burnin, cam_plugin.camera


@pytest.fixture(autouse=True)
def _keep_pygame(monkeypatch):
    # The application quits pygame at the end, the windows of the other
    # tests (created when the modules are loaded) shall stay usable
    monkeypatch.setattr(pygame, 'quit', lambda: None)


def test_session_mode_end_to_end(tmpdir):
    closed = []

    class SessionSpy(object):
        @pibooth.hookimpl
        def pibooth_session_close(self, app):
            closed.append((app.session.captures_count, app.session.aborted))

    app, burnin, camera = run_burnin(tmpdir, 5, {('PICTURE', 'session_mode'): 'True',
                                                 ('PICTURE', 'session_max_captures'): '5'},
                                     plugins=[SessionSpy()])
    assert burnin.done == 5
    assert not burnin.errors
    assert app.count.taken == 5
    assert 5 <= camera.taken <= 25

    raw = tmpdir.join('pictures', 'raw')
    assert len(raw.listdir()) == 5
    assert sum(len(session.listdir()) for session in raw.listdir()) == camera.taken
    assert len([f for f in tmpdir.join('pictures').listdir() if f.ext == '.jpg']) == 5

    report = [f for f in tmpdir.listdir() if f.basename.startswith('burnin-')]
    assert len(report) == 1
    assert "Result            : PASSED" in report[0].read()
    assert len(closed) == 5
    assert sum(count for count, _ in closed) == camera.taken
    assert not any(aborted for _, aborted in closed)


def test_fixed_mode_end_to_end(tmpdir):
    app, burnin, camera = run_burnin(tmpdir, 3)
    assert burnin.done == 3 and not burnin.errors
    assert camera.taken in range(3, 13)  # 1 or 4 captures per sequence
    assert os.path.isfile(burnin.report_file)


def test_layout_templates_end_to_end(tmpdir):
    app, burnin, camera = run_burnin(tmpdir, 4, {('EVENT', 'style'): 'hochzeit',
                                                 ('EVENT', 'names'): 'Anna & Ben'})
    assert burnin.done == 4 and not burnin.errors
    pictures = [f for f in tmpdir.join('pictures').listdir() if f.ext == '.jpg']
    assert len(pictures) == 4
    from PIL import Image as PilImage
    with PilImage.open(str(pictures[0])) as image:
        assert image.size == (1181, 1748)


def test_print_test_sheet(tmpdir):
    from pibooth.printer import print_test_sheet
    app, burnin, camera = run_burnin(tmpdir, 1)
    filename = print_test_sheet(app._config, app.printer)
    from PIL import Image as PilImage
    with PilImage.open(filename) as image:
        assert image.size == (1181, 1748)


def test_paper_counter_counts_down(tmpdir):
    app, burnin, camera = run_burnin(tmpdir, 2, {('EVENT', 'style'): 'party', ('EVENT', 'printing'): 'auto'})
    assert burnin.done == 2
    if app.printer.is_installed():
        assert app.count.paper_left == app._config.getint('PRINTER', 'paper_capacity') - app.count.printed


def test_selftest_runs_at_startup(tmpdir):
    app, burnin, camera = run_burnin(tmpdir, 1)
    assert {'camera', 'disk', 'clock'} <= {check.name for check in app.selftest}


def test_delete_the_picture_of_the_session(tmpdir):
    import os.path as osp
    app, burnin, camera = run_burnin(tmpdir, 1)
    # Back on the start view: restore the state of the final view
    picture = [f for f in tmpdir.join('pictures').listdir() if f.ext == '.jpg'][0]
    app.capture_date = picture.basename.split('_')[0]
    app.previous_picture_file = str(picture)
    rawdir = osp.join(str(tmpdir.join('pictures')), 'raw', app.capture_date)
    assert osp.isdir(rawdir)
    app._pm.hook.pibooth_session_delete(cfg=app._config, app=app)
    assert not picture.exists() and not osp.exists(rawdir)
    assert app.previous_picture_file is None
