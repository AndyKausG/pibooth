# -*- coding: utf-8 -*-

"""TheBoex theme, variant 'comic': black ground, pop colors, confetti,
starbursts and tilted stickers everywhere.
"""

import pygame

from pibooth.language import get_translated_text
from pibooth.view.theboex import (TheBoexBackground, BLACK, WHITE, LEMON, PINK, CYAN, text_surface,
                                  sticker_text, starburst, halftone, confetti, pill)

YELLOW = LEMON  # Accent color used by the window (counters, countdown)
GROUND = BLACK


class ComicBackground(TheBoexBackground):

    wordmark_color = LEMON

    def build_confetti(self, count=45, seed=3):
        self.add(confetti(self._rect.size, count=count, seed=seed), topleft=(0, 0))


class IntroBackground(ComicBackground):

    """Start view: confetti, tilted white headline on a pink band, big
    yellow starburst to start (left half).
    """

    def __init__(self, arrow_location=None, arrow_offset=0):
        ComicBackground.__init__(self, "intro")

    def build(self):
        width, height = self._rect.size
        self.build_confetti()
        self.add(halftone((int(width * 0.5), int(height * 0.6)), (60, 18, 34)), bottomright=(width, height))
        band = pygame.Surface((int(width * 0.62), int(height * 0.34)), pygame.SRCALPHA)
        band.fill(PINK)
        headline = sticker_text((self._text or '').upper(), (int(band.get_width() * 0.9), int(band.get_height() * 0.84)),
                                WHITE, max_chars=12)
        band.blit(headline, headline.get_rect(center=band.get_rect().center))
        self.add(pygame.transform.rotozoom(band, 5, 1), midleft=(-int(width * 0.02), int(height * 0.36)))

        burst = starburst(int(height * 0.21), LEMON, points=18, angle=6)
        start = get_translated_text('start') or ''
        label = text_surface(start.upper(), (int(burst.get_width() * 0.6), int(burst.get_height() * 0.22)), BLACK)
        burst.blit(label, label.get_rect(center=burst.get_rect().center))
        self.add(pygame.transform.rotozoom(burst, -8, 1), center=(int(width * 0.24), int(height * 0.76)))
        self.build_wordmark()


class IntroWithPrintBackground(IntroBackground):

    def __str__(self):
        return "{}({}:{})".format(self.__class__.__name__, "intro_print", self._text)


class AnotherBackground(ComicBackground):

    """'Another one?' view: yellow starburst for yes (left half), cyan tilted
    sticker for done (right half).
    """

    yes_key = 'another_yes'
    no_key = 'another_no'

    def __init__(self, arrow_location=None, arrow_offset=0, name="another"):
        ComicBackground.__init__(self, name)

    def build(self):
        width, height = self._rect.size
        self.build_confetti(count=25, seed=11)
        title = sticker_text((self._text or '').upper(), (int(width * 0.8), int(height * 0.26)), WHITE,
                             angle=-3, max_chars=20)
        self.add(title, midtop=(width // 2, int(height * 0.17)))

        burst = starburst(int(height * 0.24), LEMON, points=16, angle=4)
        label = text_surface(get_translated_text(self.yes_key).upper(),
                             (int(burst.get_width() * 0.55), int(burst.get_height() * 0.3)), BLACK)
        burst.blit(label, label.get_rect(center=burst.get_rect().center))
        self.add(pygame.transform.rotozoom(burst, 8, 1), center=(width // 4, int(height * 0.67)))

        done = pill((int(width * 0.36), int(height * 0.24)), CYAN, get_translated_text(self.no_key),
                    BLACK, angle=-6)
        self.add(done, center=(3 * width // 4, int(height * 0.67)))
        self.build_wordmark()


class ProcessingBackground(ComicBackground):

    """Processing view: pink comic dots and a tilted text.
    """

    def __init__(self):
        ComicBackground.__init__(self, "processing")

    def build(self):
        width, height = self._rect.size
        self.add(halftone((width, height), (90, 20, 45), step=22), topleft=(0, 0))
        text = sticker_text((self._text or '').upper(), (int(width * 0.8), int(height * 0.3)), LEMON,
                            angle=-4, max_chars=20)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class FinishedBackground(ComicBackground):

    """Last view: confetti and a huge tilted thank you.
    """

    def __init__(self):
        ComicBackground.__init__(self, "finished")

    def build(self):
        width, height = self._rect.size
        self.build_confetti(count=80, seed=7)
        text = sticker_text((self._text or '').upper(), (int(width * 0.75), int(height * 0.5)), LEMON,
                            angle=5, max_chars=10)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class OopsBackground(ComicBackground):

    def __init__(self):
        ComicBackground.__init__(self, "oops")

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
