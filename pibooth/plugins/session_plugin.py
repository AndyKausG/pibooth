# -*- coding: utf-8 -*-

import pibooth
from pibooth.session import Session
from pibooth.utils import LOGGER


class SessionPlugin(object):

    """Plugin to manage the shooting sessions.
    """

    name = 'pibooth-core:session'

    def __init__(self, plugin_manager):
        self._pm = plugin_manager

    def _close(self, cfg, app, aborted=False):
        """Close the current session and notify the plugins.
        """
        if app.session and not app.session.closed:
            app.session.close(aborted)
            LOGGER.info("Session %s closed (%s captures%s)", app.session.id,
                        app.session.captures_count, ", aborted" if aborted else "")
            self._pm.hook.pibooth_session_close(cfg=cfg, app=app)

    @pibooth.hookimpl
    def pibooth_startup(self, app):
        app.session = None

    @pibooth.hookimpl
    def state_failsafe_enter(self, cfg, app):
        self._close(cfg, app, aborted=True)

    @pibooth.hookimpl
    def state_wait_enter(self, cfg, app):
        # A session left open (settings menu opened in the meantime for instance)
        # is never continued: the next guests start a new one
        self._close(cfg, app, aborted=True)

    @pibooth.hookimpl
    def state_preview_enter(self, cfg, app):
        if not app.session or app.session.closed:
            if cfg.getboolean('PICTURE', 'session_mode'):
                app.session = Session(cfg.getint('PICTURE', 'session_max_captures'))
            else:
                app.session = Session(app.capture_nbr)
            LOGGER.info("Session %s opened", app.session.id)
            self._pm.hook.pibooth_session_open(cfg=cfg, app=app)

    @pibooth.hookimpl
    def state_capture_exit(self, app):
        app.session.add_capture()

    @pibooth.hookimpl
    def state_processing_exit(self, cfg, app):
        self._close(cfg, app)
