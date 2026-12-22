# -*- coding: utf-8 -*-

"""Burn-in test: the box plays the guests and runs sessions on its own.

Started with ``pibooth --burnin NUMBER``. The plugin touches the screen as
a guest would do (left half: take a picture / another one, right half: done
/ print), takes random numbers of captures, prints every N sessions if asked,
and reports the errors, the memory used, the temperature and the duration of
the sessions. pibooth exits at the end, with the report in the configuration
directory.
"""

import os
import os.path as osp
import time
import random
import shutil
import subprocess
from datetime import datetime

import psutil
import pygame
import pibooth
from pibooth.utils import LOGGER, PoolingTimer

LEFT, RIGHT = 0.25, 0.75


def touch(x):
    """Post a touch (finger released) at the given relative horizontal position.
    """
    pygame.event.post(pygame.event.Event(pygame.FINGERUP, x=x, y=0.5, dx=0, dy=0, touch_id=0,
                                         finger_id=0, pressure=0, window=None, burnin=True))


def read_temperature():
    """Return the CPU temperature in °C (None if unknown).
    """
    try:
        with open('/sys/class/thermal/thermal_zone0/temp', encoding='ascii') as fp:
            return int(fp.read().strip()) / 1000
    except (OSError, ValueError):
        return None


def read_throttling():
    """Return the throttling flags of a Raspberry Pi (None if unknown):
    under-voltage or overheating make the box slow and unstable.
    """
    if not shutil.which('vcgencmd'):
        return None
    try:
        output = subprocess.run(['vcgencmd', 'get_throttled'], capture_output=True, text=True,
                                timeout=5, check=False).stdout
        return output.strip().split('=')[-1] or None
    except (OSError, subprocess.SubprocessError):
        return None


class BurnInPlugin(object):

    """Plugin running sessions without anybody in front of the box.

    :param sessions: number of sessions to run
    :type sessions: int
    :param captures: (min, max) captures per session in session mode
    :type captures: tuple
    :param print_every: print every N sessions (0 to never print)
    :type print_every: int
    :param pause: seconds between two touches, as a guest would wait
    :type pause: float
    """

    name = 'pibooth-core:burnin'

    def __init__(self, plugin_manager, sessions, captures=(1, 4), print_every=0, pause=1.0, seed=None):
        self._pm = plugin_manager
        self.sessions = sessions
        self.captures = captures
        self.print_every = print_every
        self._timer = PoolingTimer(pause, False)
        self._random = random.Random(seed)
        self._action = None
        self._target = 1
        self._session_start = None
        self._started = None
        self._process = psutil.Process(os.getpid())
        self.done = 0
        self.printed = 0
        self.errors = []
        self.durations = []
        self.memory = []
        self.temperatures = []
        self.throttling = set()
        self.report_file = None

    # --- Helpers --------------------------------------------------------------

    def _plan(self, action):
        """Do the given action (a function) after the pause.
        """
        self._action = action
        self._timer.start()

    def _act(self):
        if self._action and self._timer.is_timeout():
            action, self._action = self._action, None
            action()

    def _measure(self):
        self.memory.append(self._process.memory_info().rss / 2 ** 20)
        temperature = read_temperature()
        if temperature is not None:
            self.temperatures.append(temperature)
        throttling = read_throttling()
        if throttling and throttling != '0x0':
            self.throttling.add(throttling)

    def summary(self):
        """Return the report lines.
        """
        elapsed = time.time() - self._started if self._started else 0
        lines = ["Burn-in test of pibooth {} ({})".format(pibooth.__version__, datetime.now().strftime('%Y-%m-%d %H:%M')),
                 "Sessions          : {} / {}".format(self.done, self.sessions),
                 "Printed           : {}".format(self.printed),
                 "Errors            : {}".format(len(self.errors)),
                 "Total duration    : {:.0f} min".format(elapsed / 60)]
        if self.durations:
            lines.append("Session duration  : {:.1f} s average, {:.1f} s max".format(
                sum(self.durations) / len(self.durations), max(self.durations)))
        if self.memory:
            lines.append("Memory (RSS)      : {:.0f} MB at start, {:.0f} MB at end, {:.0f} MB max".format(
                self.memory[0], self.memory[-1], max(self.memory)))
        if self.temperatures:
            lines.append("CPU temperature   : {:.0f} °C max".format(max(self.temperatures)))
        lines.append("Throttling        : {}".format(
            ", ".join(sorted(self.throttling)) if self.throttling else "none detected"))
        for when, error in self.errors:
            lines.append("  error after session {}: {}".format(when, error))
        verdict = "PASSED" if not self.errors and self.done >= self.sessions and not self.throttling else "FAILED"
        lines.append("Result            : {}".format(verdict))
        return lines

    # --- Hooks ----------------------------------------------------------------

    @pibooth.hookimpl
    def pibooth_startup(self, cfg, app):
        self._started = time.time()
        self.report_file = cfg.join_path("burnin-{}.log".format(datetime.now().strftime('%Y%m%d-%H%M%S')))
        self._measure()
        LOGGER.info("Burn-in test: %s sessions", self.sessions)

    @pibooth.hookimpl
    def pibooth_cleanup(self):
        self._measure()
        lines = self.summary()
        for line in lines:
            LOGGER.info(line)
        if self.report_file:
            os.makedirs(osp.dirname(self.report_file), exist_ok=True)
            with open(self.report_file, 'w', encoding='utf-8') as fp:
                fp.write("\n".join(lines) + "\n")
            LOGGER.info("Burn-in report written in '%s'", self.report_file)

    @pibooth.hookimpl
    def state_failsafe_enter(self, app):
        error = "failsafe state (see the log)"
        self.errors.append((self.done, error))
        LOGGER.error("Burn-in: error during session %s", self.done + 1)

    @pibooth.hookimpl
    def state_wait_enter(self):
        if self.done >= self.sessions:
            self._plan(lambda: pygame.event.post(pygame.event.Event(pygame.QUIT)))
        else:
            self._plan(lambda: touch(LEFT))

    @pibooth.hookimpl
    def state_wait_do(self):
        self._act()

    @pibooth.hookimpl
    def state_wait_exit(self):
        self._session_start = time.time()
        self._target = self._random.randint(*self.captures)

    @pibooth.hookimpl
    def state_choose_enter(self):
        self._plan(lambda: touch(self._random.choice((LEFT, RIGHT))))

    @pibooth.hookimpl
    def state_choose_do(self):
        self._act()

    @pibooth.hookimpl
    def state_another_enter(self, app):
        self._plan(lambda: touch(LEFT if app.session.captures_count < self._target else RIGHT))

    @pibooth.hookimpl
    def state_another_do(self):
        self._act()

    @pibooth.hookimpl
    def state_processing_exit(self):
        self.done += 1
        if self._session_start:
            self.durations.append(time.time() - self._session_start)
        self._measure()
        if self.done % 10 == 0 or self.done == self.sessions:
            LOGGER.info("Burn-in: %s/%s sessions, %s errors, %.0f MB, %s °C", self.done, self.sessions,
                        len(self.errors), self.memory[-1],
                        self.temperatures[-1] if self.temperatures else '?')

    @pibooth.hookimpl
    def state_print_enter(self):
        if self.print_every and self.done % self.print_every == 0:
            self._plan(lambda: touch(RIGHT))
        else:
            self._action = None  # Let the print view time out

    @pibooth.hookimpl
    def state_print_do(self):
        if self._action and self._timer.is_timeout():
            self.printed += 1
        self._act()
