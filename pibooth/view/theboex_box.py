# -*- coding: utf-8 -*-

"""TheBoex theme, variant 'box': drawn after the box itself, the mustard
yellow of its front, the round beauty dish above the lens, comic dots, a
starburst button and confetti.
"""

import pygame

from pibooth.language import get_translated_text
from pibooth.view.theboex import (TheBoexBackground, BLACK, WHITE, MUSTARD, MUSTARD_DARK, text_surface,
                                  sticker_text, starburst, rings, halftone, pill, camera_icon)

YELLOW = MUSTARD  # Accent color used by the window (counters, countdown)
GROUND = BLACK


class IntroBackground(TheBoexBackground):

    """Start view, the front of the box on screen: mustard ground, beauty dish
    rings, tilted headline and a black starburst to start (left half: touch area of the capture). The last
    picture is shown on the right by the window.
    """

    ground = MUSTARD
    wordmark_color = BLACK

    def __init__(self, arrow_location=None, arrow_offset=0):
        TheBoexBackground.__init__(self, "intro")

    def build(self):
        width, height = self._rect.size
        dish = int(height * 0.75)
        self.add(rings(dish, (MUSTARD_DARK, MUSTARD), count=6), center=(int(width * 0.78), int(height * 0.55)))
        self.add(halftone((int(width * 0.45), int(height * 0.4)), MUSTARD_DARK), bottomleft=(0, height))

        headline = sticker_text((self._text or '').upper(), (int(width * 0.46), int(height * 0.36)), BLACK, angle=6)
        self.add(headline, midleft=(self.margin, int(height * 0.38)))

        burst = starburst(int(height * 0.2), BLACK, angle=8)
        icon = camera_icon((int(height * 0.14), int(height * 0.1)), MUSTARD, BLACK)
        burst.blit(icon, icon.get_rect(center=burst.get_rect().center))
        self.add(burst, center=(int(width * 0.22), int(height * 0.76)))
        self.build_wordmark()


class IntroWithPrintBackground(IntroBackground):

    def __str__(self):
        return "{}({}:{})".format(self.__class__.__name__, "intro_print", self._text)


class AnotherBackground(TheBoexBackground):

    """'Another one?' view: a black starburst for yes (left half), a white
    tilted sticker for done (right half), on the mustard of the box.
    """

    ground = MUSTARD
    wordmark_color = BLACK

    yes_key = 'another_yes'
    no_key = 'another_no'

    def __init__(self, arrow_location=None, arrow_offset=0, name="another"):
        TheBoexBackground.__init__(self, name)

    def build(self):
        width, height = self._rect.size
        self.add(halftone((int(width * 0.5), int(height * 0.5)), MUSTARD_DARK), bottomright=(width, height))
        title = sticker_text((self._text or '').upper(), (int(width * 0.8), int(height * 0.26)), BLACK,
                             angle=-3, max_chars=20)
        self.add(title, midtop=(width // 2, int(height * 0.17)))

        burst = starburst(int(height * 0.24), BLACK, points=16, angle=4)
        label = text_surface(get_translated_text(self.yes_key).upper(),
                             (int(burst.get_width() * 0.55), int(burst.get_height() * 0.3)), MUSTARD)
        burst.blit(label, label.get_rect(center=burst.get_rect().center))
        self.add(pygame.transform.rotozoom(burst, 8, 1), center=(width // 4, int(height * 0.67)))

        done = pill((int(width * 0.36), int(height * 0.24)), WHITE, get_translated_text(self.no_key),
                    BLACK, border=BLACK, angle=-6)
        self.add(done, center=(3 * width // 4, int(height * 0.67)))
        self.build_wordmark()


class ProcessingBackground(TheBoexBackground):

    """Processing view: mustard ground, comic dots, big black text.
    """

    ground = MUSTARD
    wordmark_color = BLACK

    def __init__(self):
        TheBoexBackground.__init__(self, "processing")

    def build(self):
        width, height = self._rect.size
        self.add(halftone((width, height), MUSTARD_DARK, step=22), topleft=(0, 0))
        text = sticker_text((self._text or '').upper(), (int(width * 0.8), int(height * 0.3)), BLACK,
                            angle=-4, max_chars=20)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class FinishedBackground(TheBoexBackground):

    """Last view: the beauty dish rings and a huge tilted thank you.
    """

    ground = MUSTARD
    wordmark_color = BLACK

    def __init__(self):
        TheBoexBackground.__init__(self, "finished")

    def build(self):
        width, height = self._rect.size
        self.add(rings(int(height * 0.7), (MUSTARD_DARK, MUSTARD), count=6), center=(width // 2, height // 2))
        text = sticker_text((self._text or '').upper(), (int(width * 0.75), int(height * 0.5)), BLACK,
                            angle=5, max_chars=10)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class OopsBackground(TheBoexBackground):

    """Error view (shown 2 seconds before going back to the start).
    """

    def __init__(self):
        TheBoexBackground.__init__(self, "oops")

    def build(self):
        width, height = self._rect.size
        text = sticker_text((self._text or '').upper(), (int(width * 0.8), int(height * 0.24)), WHITE,
                            max_chars=30)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class DeleteBackground(AnotherBackground):

    """Confirmation of the 'oops, delete' button: left deletes, right keeps."""

    yes_key = 'delete_yes'
    no_key = 'delete_no'

    def __init__(self, arrow_location=None, arrow_offset=0):
        AnotherBackground.__init__(self, arrow_location, arrow_offset, name="delete_confirm")
