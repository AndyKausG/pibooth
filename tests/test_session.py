# -*- coding: utf-8 -*-

import pygame
import pytest
from pibooth.session import Session, pick_captures
from pibooth.plugins.session_plugin import SessionPlugin
from pibooth.plugins.view_plugin import ViewPlugin


class ConfigStub(object):

    """The part of the configuration read by the session and view plugins."""

    def __init__(self, session_mode=True, max_captures=3, another_delay=15):
        self.values = {('PICTURE', 'session_mode'): session_mode,
                       ('PICTURE', 'session_max_captures'): max_captures,
                       ('WINDOW', 'another_delay'): another_delay,
                       ('WINDOW', 'chosen_delay'): 0}

    def getboolean(self, section, option):
        return bool(self.values[(section, option)])

    def is_session_mode(self):
        return self.getboolean('PICTURE', 'session_mode')

    def getint(self, section, option):
        return int(self.values[(section, option)])

    def getfloat(self, section, option):
        return float(self.values[(section, option)])


class HookRecorder(object):

    """Stand-in for the plugin manager: records the session hooks calls."""

    def __init__(self):
        self.calls = []
        self.hook = self

    def pibooth_session_open(self, cfg, app):
        self.calls.append(('open', app.session))

    def pibooth_session_close(self, cfg, app):
        self.calls.append(('close', app.session))


class AppStub(object):

    def __init__(self, events_key=None):
        self.session = None
        self.capture_nbr = None
        self.capture_choices = (4, 1)
        self._key = events_key

    def find_capture_event(self, events):
        return events[0] if events else None

    def find_choice_event(self, events):
        if not events:
            return None
        return pygame.event.Event(pygame.KEYDOWN, key=events[0])


class WindowStub(object):

    def __init__(self):
        self.shown = []

    def show_another(self):
        self.shown.append('another')

    def set_capture_number(self, current, total):
        self.shown.append((current, total))


# --- Session ------------------------------------------------------------------


def test_session_id_is_unguessable_and_unique():
    ids = {Session().id for _ in range(100)}
    assert len(ids) == 100
    assert all(len(sid) == 32 and int(sid, 16) >= 0 for sid in ids)


def test_session_counts_captures_until_full():
    session = Session(max_captures=2)
    assert not session.is_full
    session.add_capture()
    session.add_capture()
    assert session.captures_count == 2
    assert session.is_full


def test_session_without_limit_is_never_full():
    session = Session()
    for _ in range(50):
        session.add_capture()
    assert not session.is_full


def test_closed_session_refuses_captures():
    session = Session()
    session.close(aborted=True)
    assert session.closed and session.aborted
    with pytest.raises(RuntimeError):
        session.add_capture()


@pytest.mark.parametrize('count, maximum, expected', [
    (3, 4, [0, 1, 2]),
    (4, 4, [0, 1, 2, 3]),
    (9, 4, [0, 3, 5, 8]),
    (12, 4, [0, 4, 7, 11]),
    (5, 2, [0, 4]),
    (5, 1, [4]),
])
def test_pick_captures_spreads_over_the_session(count, maximum, expected):
    assert pick_captures(list(range(count)), maximum) == expected


def test_pick_captures_needs_at_least_one():
    with pytest.raises(ValueError):
        pick_captures([1, 2], 0)


# --- Session plugin -----------------------------------------------------------


def test_session_lifecycle():
    pm, cfg, app = HookRecorder(), ConfigStub(max_captures=5), AppStub()
    plugin = SessionPlugin(pm)
    plugin.pibooth_startup(app)
    assert app.session is None

    plugin.state_preview_enter(cfg, app)
    session = app.session
    assert pm.calls == [('open', session)]
    assert session.max_captures == 5

    plugin.state_capture_exit(app)
    plugin.state_preview_enter(cfg, app)  # Another capture: same session
    plugin.state_capture_exit(app)
    assert app.session is session and session.captures_count == 2
    assert len(pm.calls) == 1

    plugin.state_processing_exit(cfg, app)
    assert session.closed and not session.aborted
    assert pm.calls[-1] == ('close', session)

    plugin.state_wait_enter(cfg, app)  # Already closed: not closed again
    assert len(pm.calls) == 2

    plugin.state_preview_enter(cfg, app)
    assert app.session is not session, "A new session shall be opened"


def test_session_in_fixed_mode_is_limited_to_the_chosen_number():
    pm, cfg, app = HookRecorder(), ConfigStub(session_mode=False), AppStub()
    app.capture_nbr = 4
    SessionPlugin(pm).state_preview_enter(cfg, app)
    assert app.session.max_captures == 4


@pytest.mark.parametrize('state', ['state_failsafe_enter', 'state_wait_enter'])
def test_unfinished_session_is_aborted(state):
    pm, cfg, app = HookRecorder(), ConfigStub(), AppStub()
    plugin = SessionPlugin(pm)
    plugin.state_preview_enter(cfg, app)
    getattr(plugin, state)(cfg, app)
    assert app.session.closed and app.session.aborted
    assert pm.calls[-1] == ('close', app.session)


# --- View plugin (session mode) -----------------------------------------------


def _view_after_captures(count, max_captures=3, session_mode=True):
    cfg, app = ConfigStub(session_mode=session_mode, max_captures=max_captures), AppStub()
    app.session = Session(max_captures)
    view = ViewPlugin(None)
    view.count = count
    return view, cfg, app


def test_start_skips_the_layout_choice_in_session_mode():
    view, cfg, app = _view_after_captures(0)
    assert view.state_wait_validate(cfg, app, events=['capture']) == 'preview'


def test_another_capture_is_asked_until_the_session_is_full():
    view, cfg, app = _view_after_captures(2, max_captures=3)
    assert view.state_capture_validate(cfg, app) == 'another'
    view.count = 3
    assert view.state_capture_validate(cfg, app) == 'processing'


def test_fixed_mode_is_unchanged():
    view, cfg, app = _view_after_captures(1, session_mode=False)
    app.capture_nbr = 4
    assert view.state_capture_validate(cfg, app) == 'preview'
    view.count = 4
    assert view.state_capture_validate(cfg, app) == 'processing'


@pytest.mark.parametrize('key, expected', [(pygame.K_LEFT, 'preview'),
                                           (pygame.K_RIGHT, 'processing')])
def test_another_answer(key, expected):
    view, cfg, app = _view_after_captures(1)
    win = WindowStub()
    view.state_another_enter(cfg, app, win)
    assert win.shown == ['another']
    assert view.state_another_validate(app, [key]) == expected


def test_another_without_answer_closes_the_session():
    view, cfg, app = _view_after_captures(1)
    view.state_another_enter(cfg, app, WindowStub())
    assert view.state_another_validate(app, []) is None
    view.another_timer.timeout = 0
    assert view.state_another_validate(app, []) == 'processing'


def test_capture_dots_grow_with_the_session():
    view, cfg, app = _view_after_captures(4)
    win = WindowStub()
    view.state_preview_enter(cfg, app, win)
    assert win.shown == [(5, 5)]
