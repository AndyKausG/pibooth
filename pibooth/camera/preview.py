# -*- coding: utf-8 -*-

"""Background acquisition of the preview images."""

import threading
from pibooth.utils import LOGGER


class PreviewGrabber(threading.Thread):

    """Thread fetching and preparing the preview images while the main loop
    displays the previous one: the camera transfer (USB) and the image
    processing no longer add up in the display loop.

    :param fetch: function returning the raw data of a new preview image
    :type fetch: callable
    :param process: function converting raw data to the image to display
    :type process: callable
    :param lock: lock held while the camera is accessed
    :type lock: :py:class:`threading.Lock`
    """

    def __init__(self, fetch, process, lock):
        super(PreviewGrabber, self).__init__(name="preview-grabber", daemon=True)
        self._fetch = fetch
        self._process = process
        self._lock = lock
        self._stop_event = threading.Event()
        self._condition = threading.Condition()
        self._image = None
        self._frame = 0
        self.error = None

    def run(self):
        while not self._stop_event.is_set():
            try:
                with self._lock:
                    if self._stop_event.is_set():
                        break
                    data = self._fetch()
                image = self._process(data)
            except Exception as ex:  # pylint: disable=broad-except
                LOGGER.warning("Preview acquisition stopped: %s", ex)
                with self._condition:
                    self.error = ex
                    self._condition.notify_all()
                return
            with self._condition:
                self._image = image
                self._frame += 1
                self._condition.notify_all()

    def get(self, last_frame=0, timeout=2.0):
        """Return ``(frame_number, image)`` of an image newer than
        ``last_frame``, waiting for it at most ``timeout`` seconds (the
        newest one is returned when the delay is over).

        :return: ``(frame_number, image)``, image is None if the acquisition
                 failed before providing any image
        """
        with self._condition:
            self._condition.wait_for(lambda: self._frame != last_frame or self.error is not None
                                     or self._stop_event.is_set(), timeout)
            return self._frame, self._image

    def stop(self, timeout=5.0):
        """Stop the acquisition and wait for the thread end.
        """
        self._stop_event.set()
        with self._condition:
            self._condition.notify_all()
        if self.is_alive() and threading.current_thread() is not self:
            self.join(timeout)
