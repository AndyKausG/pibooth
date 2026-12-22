# -*- coding: utf-8 -*-

"""PIN pad protecting the settings menu of an unattended photobooth."""

import hmac
import pygame

from pibooth import fonts
from pibooth.language import get_translated_text
from pibooth.utils import LOGGER, PoolingTimer, get_event_pos

GRANTED = 'granted'
CANCELLED = 'cancelled'

CANCEL_KEY = 'x'
DELETE_KEY = '<'
KEYS = ('1', '2', '3',
        '4', '5', '6',
        '7', '8', '9',
        CANCEL_KEY, '0', DELETE_KEY)


class PinPad(object):

    """Ask the PIN before opening the settings menu.

    The pad is cancelled after ``max_attempts`` wrong PINs or ``timeout``
    seconds without input, so that a box left alone never stays blocked on it.

    :param window: window to draw on
    :type window: :py:class:`pibooth.view.window.PiWindow`
    :param pin: expected PIN (digits only)
    :type pin: str
    :param timeout: seconds without input before cancelling
    :type timeout: float
    :param max_attempts: number of wrong PINs before cancelling
    :type max_attempts: int
    """

    def __init__(self, window, pin, timeout=30, max_attempts=3):
        if not pin or not pin.isdigit():
            raise ValueError("The PIN shall be made of digits only")
        self._win = window
        self._pin = pin
        self._max_attempts = max_attempts
        self._timer = PoolingTimer(timeout)
        self.entered = ''
        self.attempts = 0
        self.wrong = False
        self._keys_rects = {}

    def _press(self, key):
        """Apply a key press and return the result (None if not finished).
        """
        self._timer.start()  # Restart the inactivity delay
        if key == CANCEL_KEY:
            return CANCELLED
        if key == DELETE_KEY:
            self.entered = self.entered[:-1]
            return None

        self.wrong = False
        self.entered += key
        if len(self.entered) < len(self._pin):
            return None

        if hmac.compare_digest(self.entered.encode(), self._pin.encode()):
            LOGGER.info("Settings menu unlocked")
            return GRANTED

        self.attempts += 1
        self.entered = ''
        self.wrong = True
        LOGGER.warning("Wrong PIN for the settings menu (%s/%s)", self.attempts, self._max_attempts)
        if self.attempts >= self._max_attempts:
            return CANCELLED
        return None

    def _find_key(self, event):
        """Return the key corresponding to the event (None if not a key).
        """
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return CANCEL_KEY
            if event.key == pygame.K_BACKSPACE:
                return DELETE_KEY
            if getattr(event, 'unicode', '') in KEYS[:9] + ('0',):
                return event.unicode
            return None
        if (event.type == pygame.MOUSEBUTTONUP and event.button == 1 and not getattr(event, 'touch', False))\
                or event.type == pygame.FINGERUP:
            # SDL reports a touch both as a finger and as a mouse event: the
            # mouse one is dropped to not count the press twice
            pos = get_event_pos(self._win.surface.get_size(), event)
            for key, rect in self._keys_rects.items():
                if rect.collidepoint(pos):
                    return key
        return None

    def process(self, events):
        """Process the events, draw the pad and return the result:
        ``GRANTED``, ``CANCELLED`` or None while waiting for the PIN.
        """
        for event in events:
            key = self._find_key(event)
            if key:
                result = self._press(key)
                if result:
                    return result
        if self._timer.is_timeout():
            LOGGER.info("No PIN entered, settings menu not opened")
            return CANCELLED
        self.draw()
        return None

    def draw(self):
        """Draw the pad on the window.
        """
        surface = self._win.surface
        width, height = surface.get_size()
        color = self._win.text_color
        surface.fill((0, 0, 0))

        # Title and entered digits (shown as stars) on the left
        left = pygame.Rect(0, 0, width * 0.4, height)
        title = get_translated_text('pin_wrong' if self.wrong else 'pin') or 'PIN'
        self._blit_text(surface, title, pygame.Rect(left.x + 10, height * 0.2, left.width - 20, height * 0.2), color)
        stars = '*' * len(self.entered) + '_' * (len(self._pin) - len(self.entered))
        self._blit_text(surface, ' '.join(stars), pygame.Rect(left.x + 10, height * 0.5, left.width - 20, height * 0.25),
                        color)

        # Keys (3 columns x 4 rows) on the right
        self._keys_rects = {}
        pad = pygame.Rect(width * 0.42, 0, width * 0.58, height).inflate(-10, -10)
        key_w, key_h = pad.width // 3, pad.height // 4
        for i, key in enumerate(KEYS):
            rect = pygame.Rect(pad.x + (i % 3) * key_w, pad.y + (i // 3) * key_h, key_w, key_h).inflate(-8, -8)
            self._keys_rects[key] = rect
            pygame.draw.rect(surface, color, rect, 2, border_radius=8)
            label = {CANCEL_KEY: 'X', DELETE_KEY: '<-'}.get(key, key)
            self._blit_text(surface, label, rect.inflate(-rect.width // 3, -rect.height // 4), color)

    @staticmethod
    def _blit_text(surface, text, rect, color):
        font = fonts.get_pygame_font(text, fonts.CURRENT, rect.width, rect.height)
        text_surface = font.render(text, True, color)
        surface.blit(text_surface, text_surface.get_rect(center=rect.center))
