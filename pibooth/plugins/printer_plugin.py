# -*- coding: utf-8 -*-

import pibooth
from pibooth.utils import LOGGER


class PrinterPlugin(object):

    """Plugin to manage the printer.
    """

    name = 'pibooth-core:printer'

    def __init__(self, plugin_manager):
        self._pm = plugin_manager

    def print_picture(self, cfg, app):
        LOGGER.info("Send final picture to printer")
        adjust = (cfg.getfloat('PRINTER', 'print_gamma'), cfg.getfloat('PRINTER', 'print_saturation'),
                  cfg.getfloat('PRINTER', 'print_sharpen'))
        jobs = app.printer.print_file(app.previous_picture_file, cfg.getint('PRINTER', 'pictures_per_page'),
                                      adjust=adjust)
        app.print_jobs = list(getattr(app, 'print_jobs', None) or []) + list(jobs or [])
        app.count.printed += 1
        app.count.remaining_duplicates -= 1
        # Counted down for each printed sheet, reset when a cassette is inserted
        app.count.paper_left = max(0, app.count.paper_left - 1)
        if app.count.paper_left == 0:
            LOGGER.warning("Paper cassette probably empty: insert a new one and reset the counter in the menu")
        elif app.count.paper_left <= cfg.getint('PRINTER', 'paper_warning'):
            LOGGER.warning("Paper low: %s print(s) left in the cassette", app.count.paper_left)

    @pibooth.hookimpl
    def pibooth_cleanup(self, app):
        app.printer.quit()

    @pibooth.hookimpl
    def state_failsafe_enter(self, cfg, app):
        """Reset variables set in this plugin.
        """
        app.count.remaining_duplicates = cfg.getint('PRINTER', 'max_duplicates')

    @pibooth.hookimpl
    def state_wait_do(self, cfg, app, events):
        if app.find_print_event(events) and app.previous_picture_file and app.printer.is_installed()\
                and cfg.printing_mode() != 'off':

            if app.count.remaining_duplicates <= 0:
                LOGGER.warning("Too many duplicates sent to the printer (%s max)",
                               cfg.getint('PRINTER', 'max_duplicates'))
                return

            elif not app.printer.is_ready():
                LOGGER.warning("Maximum number of printed pages reached (%s/%s max)", app.count.printed,
                               cfg.getint('PRINTER', 'max_pages'))
                return

            self.print_picture(cfg, app)

    @pibooth.hookimpl
    def state_processing_enter(self, cfg, app):
        app.count.remaining_duplicates = cfg.getint('PRINTER', 'max_duplicates')
        app.print_jobs = []

    @pibooth.hookimpl
    def pibooth_session_delete(self, cfg, app):
        jobs = getattr(app, 'print_jobs', None) or []
        if jobs and app.printer.is_installed():
            cancelled = app.printer.cancel_jobs(jobs)
            LOGGER.info("Deleted picture: %s of %s print job(s) cancelled", cancelled, len(jobs))
        app.print_jobs = []

    @pibooth.hookimpl
    def state_processing_do(self, cfg, app):
        if app.previous_picture_file and app.printer.is_ready():
            number = cfg.auto_print_count()
            if number == 'max':
                number = cfg.getint('PRINTER', 'max_duplicates')
            for i in range(number):
                if app.count.remaining_duplicates > 0:
                    self.print_picture(cfg, app)

    @pibooth.hookimpl
    def state_print_do(self, cfg, app, events):
        if app.find_print_event(events) and app.previous_picture_file:
            self.print_picture(cfg, app)
