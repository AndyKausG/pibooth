# -*- coding: utf-8 -*-

"""Pibooth printer handling.
"""

try:
    import cups
    from cups_notify import Subscriber, event
except ImportError:
    cups = None  # CUPS is optional

import os
import tempfile
import os.path as osp

import pygame
from PIL import Image
from pibooth.utils import LOGGER
from pibooth.pictures import get_picture_factory
from pibooth.layouts import tone


PRINTER_TASKS_UPDATED = pygame.USEREVENT + 2

PAPER_FORMATS = {
    '2x6': (2, 6),      # 2x6 pouces - 5x15 cm - 51x152 mm
    '3,5x5': (3.5, 5),  # 3,5x5 pouces - 9x13 cm - 89x127 mm
    '4x6': (4, 6),      # 4x6 pouces - 10x15 cm - 101x152 mm
    '5x7': (5, 7),      # 5x7 pouces - 13x18 cm - 127x178 mm
    '6x8': (6, 8),      # 6x8 pouces - 15x20 cm - 152x203 mm
    '6x9': (6, 9),      # 6x9 pouces - 15x23 cm - 152x229 mm
}


class Printer(object):

    def __init__(self, name='default', max_pages=-1, options=None, counters=None):
        self._conn = None
        self._notifier = None
        self.name = None
        self.max_pages = max_pages
        self.options = options
        self.count = counters
        if not cups:
            LOGGER.warning("No printer found (pycups or pycups-notify not installed)")
            return  # CUPS is not installed

        try:
            self._conn = cups.Connection()
            self._notifier = Subscriber(self._conn)
        except Exception as ex:
            LOGGER.warning("No printer found (can not connect to the CUPS server: %s)", ex)
            self._conn = None
            self._notifier = None
            return

        if not name or name.lower() == 'default':
            self.name = self._conn.getDefault()
            if not self.name and self._conn.getPrinters():
                self.name = list(self._conn.getPrinters().keys())[0]  # Take first one
        elif name in self._conn.getPrinters():
            self.name = name

        if not self.name:
            if name.lower() == 'default':
                LOGGER.warning("No printer configured in CUPS (see http://localhost:631)")
            else:
                LOGGER.warning("No printer named '%s' in CUPS (see http://localhost:631)", name)
        else:
            LOGGER.info("Connected to printer '%s'", self.name)

        if self.options and not isinstance(self.options, dict):
            LOGGER.warning("Invalid printer options '%s', dict is expected", self.options)
            self.options = {}
        elif not self.options:
            self.options = {}

    def _on_event(self, evt):
        """
        Call for each new printer event.
        """
        try:
            LOGGER.info(evt.title)
            pygame.event.post(pygame.event.Event(PRINTER_TASKS_UPDATED, evt=evt))
        except Exception as ex:
            # Called from the notifier thread, an exception would kill it silently
            LOGGER.warning("Error while handling printer event: %s", ex)

    def is_installed(self):
        """Return True if the CUPS server is available for printing.
        """
        return cups is not None and self.name is not None

    def is_ready(self):
        """Return False if paper/ink counter is reached or printing is disabled.
        """
        if not self.is_installed():
            return False
        if self.max_pages < 0 or self.count is None:  # No limit
            return True
        return self.count.printed < self.max_pages

    def get_state(self):
        """Return (ok, message) for the CUPS printer state: not ok when the
        printer is stopped or reports an error (no paper, no ink...).
        """
        if not self.is_installed():
            return False, ''
        try:
            attrs = self._conn.getPrinters()[self.name]
        except Exception as ex:  # pylint: disable=broad-except
            return False, str(ex)
        reasons = [reason for reason in attrs.get('printer-state-reasons', [])
                   if reason not in ('none', '') and not reason.endswith('-report')]
        stopped = attrs.get('printer-state') == 5  # IPP_PRINTER_STOPPED
        if stopped or reasons:
            return False, attrs.get('printer-state-message') or ', '.join(reasons) or 'stopped'
        return True, ''

    def print_file(self, filename, copies=1, adjust=None):
        """Send a file to the CUPS server to the default printer.

        :param adjust: (gamma, saturation, sharpen) applied to the printed
                       file only (see ``pibooth.layouts.tone.print_adjust``)
        """
        if not self.name:
            raise EnvironmentError("No printer found (check config file or CUPS config)")
        if not osp.isfile(filename):
            raise IOError("No such file or directory: {}".format(filename))
        if self._notifier and not self._notifier.is_subscribed(self._on_event):
            self._notifier.subscribe(self._on_event, [event.CUPS_EVT_JOB_COMPLETED,
                                                      event.CUPS_EVT_JOB_CREATED,
                                                      event.CUPS_EVT_JOB_STOPPED,
                                                      event.CUPS_EVT_PRINTER_STATE_CHANGED,
                                                      event.CUPS_EVT_PRINTER_STOPPED])

        if adjust and tuple(adjust) != (1.0, 1.0, 0.0):
            with tempfile.NamedTemporaryFile(suffix=osp.basename(filename)) as fp:
                with Image.open(filename) as picture:
                    tone.print_adjust(picture, *adjust).save(fp.name, 'JPEG', quality=95,
                                                             dpi=picture.info.get('dpi', (300, 300)))
                return self.print_file(fp.name, copies)

        if copies > 1:
            with tempfile.NamedTemporaryFile(suffix=osp.basename(filename)) as fp:
                picture = Image.open(filename)
                factory = get_picture_factory((picture,) * copies)
                # Don't call setup factory hook here, as the selected parameters
                # are the one necessary to render several pictures on same page.
                factory.set_margin(2)
                factory.save(fp.name)
                job = self._conn.printFile(self.name, fp.name, osp.basename(filename), self.options)
        else:
            job = self._conn.printFile(self.name, filename, osp.basename(filename), self.options)
        LOGGER.debug("File '%s' sent to the printer with options %s", filename, self.options)
        return [job] if job else []

    def cancel_jobs(self, jobs):
        """Cancel the given print jobs (those not yet printed). Return the
        number of jobs cancelled."""
        cancelled = 0
        for job in jobs or []:
            try:
                self._conn.cancelJob(job)
                cancelled += 1
            except Exception as ex:  # pylint: disable=broad-except
                LOGGER.info("Print job %s not cancelled (%s)", job, ex)
        return cancelled

    def cancel_all_tasks(self):
        """Cancel all tasks in the queue.
        """
        if not self.name:
            raise EnvironmentError("No printer found (check config file or CUPS config)")
        self._conn.cancelAllJobs(self.name)

    def get_all_tasks(self):
        """Return a dict (indexed by job ID) of dicts representing all tasks
        in the queue.
        """
        if not self.name:
            return {}  # No printer found
        return self._conn.getJobs(my_jobs=True, requested_attributes=["job-id", "job-name",
                                                                      "job-uri", "job-state"])

    def quit(self):
        """Do cleanup actions.
        """
        if self._notifier:
            self._notifier.unsubscribe_all()


def print_test_sheet(config, printer=None, photo=''):
    """Create a print test sheet from the photo (the last raw capture by
    default) and send it to the printer. Return the path of the sheet.
    """
    if not photo:
        candidates = []
        for savedir in config.gettuple('GENERAL', 'directory', 'path'):
            for root, _, files in os.walk(osp.join(savedir, 'raw')):
                candidates += [osp.join(root, name) for name in files if name.lower().endswith('.jpg')]
        if not candidates:
            raise IOError("No capture found: give the path of a photo")
        photo = max(candidates, key=osp.getmtime)
    with Image.open(photo) as image:
        sheet = tone.test_sheet(image)
    filename = osp.join(osp.dirname(config.filename), 'print-test.jpg')
    sheet.save(filename, 'JPEG', quality=95, dpi=(300, 300))
    LOGGER.info("Print test sheet created from '%s': %s", photo, filename)
    if printer is None:
        printer = Printer(config.get('PRINTER', 'printer_name'), -1, config.gettyped('PRINTER', 'printer_options'))
    if printer.is_installed():
        printer.print_file(filename)
        LOGGER.info("Print test sheet sent to the printer '%s'", printer.name)
    else:
        LOGGER.warning("No printer: print the sheet yourself")
    return filename
