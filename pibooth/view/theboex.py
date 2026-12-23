# -*- coding: utf-8 -*-

"""TheBoex theme, drawn for a small touchscreen (800x480) placed under the
lens, without physical buttons: the left half of the screen means "yes / take
a picture", the right half "no / done", as in the default views.

This module holds the drawing helpers, the base view and the 'classic'
variant (black and lemon yellow, polaroids, pill buttons). The variants
'box' and 'comic' are in ``theboex_box`` and ``theboex_comic``.
"""

import io
import math
import random
import pygame
from pygame import gfxdraw

from pibooth import fonts
from pibooth.language import get_translated_text
from pibooth.view import background

BLACK = (11, 11, 11)
MUSTARD = (244, 178, 26)       # Front of the box
MUSTARD_DARK = (214, 150, 12)  # Rings of the "beauty dish"
WHITE = (255, 255, 255)
PINK = (255, 59, 107)
CYAN = (47, 211, 196)
LEMON = (255, 229, 0)
GREY = (120, 120, 120)
YELLOW = LEMON  # Accent color used by the window (counters, countdown)
GROUND = BLACK

FONT = 'Anton-Regular'
WORDMARK = 'THE BÖX'


# --- Drawing helpers ------------------------------------------------------------


def text_surface(text, size, color, font=FONT):
    """Return the surface of a single line text fitting ``size``.
    """
    pg_font = fonts.get_pygame_font(text, fonts.get_filename(font), size[0], size[1])
    return pg_font.render(text, True, color)


def wrap(text, max_chars=12):
    """Split a text on two lines when it is long (it keeps its own line breaks).
    """
    lines = text.splitlines()
    if len(lines) == 1 and len(text) > max_chars and ' ' in text:
        words = text.split()
        half = (len(words) + 1) // 2
        lines = [' '.join(words[:half]), ' '.join(words[half:])]
    return lines or ['']


def sticker_text(text, size, color, angle=0, max_chars=12):
    """Return a surface with a text of one or two lines, tilted like a sticker.
    """
    lines = wrap(text, max_chars)
    line_h = size[1] // len(lines)
    pg_font = fonts.get_pygame_font(max(lines, key=len), fonts.get_filename(FONT), size[0], line_h)
    surface = pygame.Surface(size, pygame.SRCALPHA)
    for i, line in enumerate(lines):
        rendered = pg_font.render(line, True, color)
        surface.blit(rendered, rendered.get_rect(midleft=(0, int(line_h * (i + 0.5)))))
    return pygame.transform.rotozoom(surface, angle, 1) if angle else surface


def starburst(radius, color, points=14, ratio=0.78, angle=0):
    """Return a surface with a spiky starburst (the "comic" button).
    """
    size = radius * 2 + 4
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    center = size / 2
    vertices = []
    for i in range(points * 2):
        r = radius if i % 2 == 0 else radius * ratio
        a = math.radians(angle) + math.pi * i / points
        vertices.append((center + r * math.cos(a), center + r * math.sin(a)))
    gfxdraw.filled_polygon(surface, vertices, color)
    gfxdraw.aapolygon(surface, vertices, color)
    return surface


def arrow_up(size, color):
    """Return a surface with a chunky arrow pointing up, as the ones cut in
    the front of the box pointing at the lens.
    """
    width, height = size
    surface = pygame.Surface(size, pygame.SRCALPHA)
    head = height * 0.5
    shaft = width * 0.42
    vertices = [(width / 2, 0), (width, head), ((width + shaft) / 2, head), ((width + shaft) / 2, height),
                ((width - shaft) / 2, height), ((width - shaft) / 2, head), (0, head)]
    gfxdraw.filled_polygon(surface, vertices, color)
    gfxdraw.aapolygon(surface, vertices, color)
    return surface


def rings(radius, colors, count=4):
    """Return a surface with concentric rings (the round beauty dish).
    """
    size = radius * 2
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(count):
        r = int(radius * (1 - i / count))
        color = colors[i % len(colors)]
        gfxdraw.filled_circle(surface, radius, radius, r, color)
        gfxdraw.aacircle(surface, radius, radius, r, color)
    return surface


def halftone(size, color, step=18):
    """Return a surface with comic halftone dots, growing toward one corner.
    """
    width, height = size
    surface = pygame.Surface(size, pygame.SRCALPHA)
    for y in range(step // 2, height, step):
        for x in range(step // 2, width, step):
            strength = (x / width + y / height) / 2
            r = int(step * 0.45 * strength)
            if r > 0:
                gfxdraw.filled_circle(surface, x, y, r, color)
    return surface


def confetti(size, count=70, seed=7, colors=(MUSTARD, WHITE, PINK, CYAN)):
    """Return a surface with confetti (always the same pattern).
    """
    rnd = random.Random(seed)
    surface = pygame.Surface(size, pygame.SRCALPHA)
    for _ in range(count):
        color = rnd.choice(colors)
        x, y = rnd.randrange(size[0]), rnd.randrange(size[1])
        w, h = rnd.randint(6, 14), rnd.randint(14, 28)
        piece = pygame.Surface((w, h), pygame.SRCALPHA)
        if rnd.random() < 0.3:
            gfxdraw.filled_circle(piece, w // 2, w // 2, w // 2, color)
        else:
            piece.fill(color)
        piece = pygame.transform.rotate(piece, rnd.randint(0, 359))
        surface.blit(piece, (x, y))
    return surface


def pill(size, fill, text, text_color, border=None, angle=0):
    """Return a surface with a pill shaped label (optionally tilted).
    """
    surface = pygame.Surface(size, pygame.SRCALPHA)
    radius = size[1] // 2
    pygame.draw.rect(surface, fill, surface.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(surface, border, surface.get_rect(), max(4, size[1] // 18), border_radius=radius)
    label = text_surface(text.upper(), (size[0] - size[1], int(size[1] * 0.62)), text_color)
    surface.blit(label, label.get_rect(center=surface.get_rect().center))
    return pygame.transform.rotozoom(surface, angle, 1) if angle else surface


def qrcode_surface(data, size, dark=BLACK, light=WHITE):
    """Return a square surface (at most ``size`` px) with the QR code of the
    given data.
    """
    import segno  # pylint: disable=import-outside-toplevel
    qr = segno.make(data, error='m')
    modules = qr.symbol_size(border=2)[0]
    buf = io.BytesIO()
    qr.save(buf, kind='png', scale=max(1, size // modules), border=2, dark=dark, light=light)
    buf.seek(0)
    return pygame.image.load(buf, 'qrcode.png')


def camera_icon(size, color, hole):
    """Return a surface with a simple camera drawing.
    """
    width, height = size
    surface = pygame.Surface(size, pygame.SRCALPHA)
    body = pygame.Rect(0, height * 0.22, width, height * 0.78)
    pygame.draw.rect(surface, color, body, border_radius=int(height * 0.15))
    pygame.draw.rect(surface, color, pygame.Rect(width * 0.3, 0, width * 0.4, height * 0.3),
                     border_radius=int(height * 0.08))
    center = (int(width / 2), int(body.centery))
    pygame.draw.circle(surface, hole, center, int(height * 0.3))
    pygame.draw.circle(surface, color, center, int(height * 0.19))
    return surface


# --- Views --------------------------------------------------------------------


class TheBoexBackground(background.Background):

    """Base of the TheBoex views: the parts are built when the screen size
    changes and painted at each update.
    """

    ground = BLACK
    wordmark_color = LEMON

    def __init__(self, name):
        background.Background.__init__(self, name, color=self.ground, text_color=self.wordmark_color)
        self._parts = []

    def set_color(self, color_or_path):
        pass  # The theme defines its colors

    def set_text_color(self, color):
        pass  # The theme defines its colors

    def resize(self, screen):
        if self._rect != screen.get_rect():
            self._rect = screen.get_rect()
            self._outlines = []
            self._texts = []
            self._parts = []
            self.build()
            self._need_update = True

    @property
    def margin(self):
        return int(self._rect.height * 0.06)

    def add(self, surface, **position):
        """Add a part placed like a pygame rect (``center=...``, ``topleft=...``).
        """
        self._parts.append((surface, surface.get_rect(**position)))

    def build(self):
        """Build the parts of the view (the wordmark, painted last, on top).
        """

    def build_wordmark(self):
        height = self._rect.height
        mark = text_surface(WORDMARK, (int(self._rect.width * 0.2), int(height * 0.08)), self.wordmark_color)
        self.add(mark, topleft=(self.margin, self.margin))

    def paint(self, screen):
        screen.fill(self.ground)
        for surface, pos in self._parts:
            screen.blit(surface, pos)
        self._need_update = False


def polaroid(size, angle, fill=(46, 46, 46)):
    """Return a surface with an empty polaroid frame, tilted.
    """
    width, height = size
    surface = pygame.Surface(size, pygame.SRCALPHA)
    surface.fill(WHITE)
    border = max(6, width // 22)
    pygame.draw.rect(surface, fill, pygame.Rect(border, border, width - 2 * border, height - 4 * border))
    return pygame.transform.rotozoom(surface, angle, 1)


class IntroBackground(TheBoexBackground):

    """Start view: big yellow headline and yellow pill button on the left
    (touch area of the capture), a stack of polaroids on the right where the
    window shows the last picture.
    """

    def __init__(self, arrow_location=None, arrow_offset=0):
        TheBoexBackground.__init__(self, "intro")

    def build(self):
        width, height = self._rect.size
        photo_w, photo_h = int(width * 0.36), int(width * 0.3)
        self.add(polaroid((photo_w, photo_h), 7), center=(int(width * 0.7), int(height * 0.44)))
        self.add(polaroid((photo_w, photo_h), -5), center=(int(width * 0.77), int(height * 0.6)))
        badge = starburst(int(height * 0.12), LEMON, points=12, angle=10)
        icon = camera_icon((int(height * 0.1), int(height * 0.07)), BLACK, LEMON)
        badge.blit(icon, icon.get_rect(center=badge.get_rect().center))
        self.add(badge, center=(int(width * 0.92), int(height * 0.28)))

        lines = wrap((self._text or '').upper(), 10)
        line_h = int(height * 0.44 / max(2, len(lines)))
        pg_font = fonts.get_pygame_font(max(lines, key=len), fonts.get_filename(FONT), int(width * 0.48), line_h)
        for i, line in enumerate(lines):
            self.add(pg_font.render(line, True, LEMON), topleft=(self.margin, int(height * 0.2) + i * line_h))

        start = get_translated_text('start') or ''
        btn = pill((int(width * 0.4), int(height * 0.19)), LEMON, start, BLACK)
        self.add(btn, topleft=(self.margin, int(height * 0.73)))
        self.build_wordmark()


class IntroWithPrintBackground(IntroBackground):

    def __str__(self):
        return "{}({}:{})".format(self.__class__.__name__, "intro_print", self._text)


class AnotherBackground(TheBoexBackground):

    """'Another one?' view: huge yellow question, yellow pill for yes (left
    half), white outlined pill for done (right half).
    """

    yes_key = 'another_yes'
    no_key = 'another_no'

    def __init__(self, arrow_location=None, arrow_offset=0, name="another"):
        TheBoexBackground.__init__(self, name)

    def build(self):
        width, height = self._rect.size
        title = text_surface((self._text or '').upper(), (int(width * 0.86), int(height * 0.34)), LEMON)
        self.add(title, midtop=(width // 2, int(height * 0.16)))
        size = (width // 2 - 2 * self.margin, int(height * 0.26))
        self.add(pill(size, LEMON, get_translated_text(self.yes_key), BLACK),
                 topleft=(self.margin, int(height * 0.62)))
        self.add(pill(size, BLACK, get_translated_text(self.no_key), WHITE, border=WHITE),
                 topleft=(width // 2 + self.margin, int(height * 0.62)))
        self.build_wordmark()


class ProcessingBackground(TheBoexBackground):

    """Processing view: yellow ground, black text.
    """

    ground = LEMON
    wordmark_color = BLACK

    def __init__(self):
        TheBoexBackground.__init__(self, "processing")

    def build(self):
        width, height = self._rect.size
        text = text_surface((self._text or '').upper(), (int(width * 0.8), int(height * 0.28)), BLACK)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class FinishedBackground(TheBoexBackground):

    """Last view: yellow ground, confetti, huge black thank you, a tilted
    polaroid.
    """

    ground = LEMON
    wordmark_color = BLACK

    def __init__(self):
        TheBoexBackground.__init__(self, "finished")

    def build(self):
        width, height = self._rect.size
        self.add(confetti((width, height), count=80, seed=5, colors=(BLACK, WHITE, PINK, CYAN)), topleft=(0, 0))
        self.add(polaroid((int(width * 0.24), int(width * 0.2)), -8), center=(int(width * 0.83), int(height * 0.7)))
        text = sticker_text((self._text or '').upper(), (int(width * 0.6), int(height * 0.5)), BLACK, max_chars=10)
        self.add(text, midleft=(self.margin, height // 2))
        self.build_wordmark()


class CaptureBackground(TheBoexBackground):

    """Background of the preview and countdown: two big arrows pointing up at
    the lens above the screen, on each side of the preview.
    """

    def __init__(self):
        TheBoexBackground.__init__(self, "capture")

    def build(self):
        width, height = self._rect.size
        arrow = arrow_up((int(width * 0.11), int(height * 0.34)), LEMON)
        self.add(arrow, midbottom=(int(width * 0.09), int(height * 0.62)))
        self.add(arrow, midbottom=(int(width * 0.91), int(height * 0.62)))
        self.build_wordmark()


class QrCodeBackground(TheBoexBackground):

    """'Your pictures on your phone' view: yellow ground, black headline, the
    QR code on a white tilted card (the code itself is drawn by the window).
    """

    ground = LEMON
    wordmark_color = BLACK

    def __init__(self, data):
        TheBoexBackground.__init__(self, "qrcode")
        self.data = data

    def __str__(self):
        return "{}({})".format(self.__class__.__name__, self.data)

    def build(self):
        width, height = self._rect.size
        text_w = int(width * 0.5) - 2 * self.margin
        lines = wrap((self._text or '').upper(), 14)
        line_h = int(height * 0.5 / max(2, len(lines)))
        pg_font = fonts.get_pygame_font(max(lines, key=len), fonts.get_filename(FONT), text_w, line_h)
        for i, line in enumerate(lines):
            self.add(pg_font.render(line, True, BLACK), topleft=(self.margin, int(height * 0.2) + i * line_h))
        hint = get_translated_text('qrcode_hint') or ''
        if hint:
            self.add(sticker_text(hint, (text_w, int(height * 0.14)), BLACK, max_chars=24),
                     topleft=(self.margin, int(height * 0.74)))
        card = pygame.Surface((int(height * 0.72), int(height * 0.72)), pygame.SRCALPHA)
        pygame.draw.rect(card, WHITE, card.get_rect(), border_radius=int(height * 0.04))
        code = qrcode_surface(self.data, int(height * 0.6))
        card.blit(code, code.get_rect(center=card.get_rect().center))
        self.add(pygame.transform.rotozoom(card, 3, 1), center=(int(width * 0.75), int(height * 0.52)))
        self.build_wordmark()


class ResultBackground(TheBoexBackground):

    """Last view of a session: the final picture as a tilted polaroid on the
    left, the QR code giving access to the pictures on the right (or a big
    thank you when the pictures are not published), confetti around.
    """

    def __init__(self, pil_image, qr_data=None):
        TheBoexBackground.__init__(self, "finished")
        self.picture = pil_image
        self.qr_data = qr_data

    def __str__(self):
        return "{}({}:{}:{})".format(self.__class__.__name__, id(self.picture), self.qr_data, self._text)

    def build_polaroid(self, box):
        """Return the picture in a white frame fitting ``box`` (width, height).
        """
        border = max(8, box[0] // 24)
        scale = min((box[0] - 2 * border) / self.picture.width, (box[1] - 4 * border) / self.picture.height)
        size = (max(1, int(self.picture.width * scale)), max(1, int(self.picture.height * scale)))
        image = self.picture.convert('RGB').resize(size)
        photo = pygame.image.fromstring(image.tobytes(), size, 'RGB')
        frame = pygame.Surface((size[0] + 2 * border, size[1] + 4 * border), pygame.SRCALPHA)
        frame.fill(WHITE)
        frame.blit(photo, (border, border))
        return frame

    def build(self):
        width, height = self._rect.size
        self.add(confetti((width, height), count=60, seed=9, colors=(LEMON, WHITE, PINK, CYAN)), topleft=(0, 0))
        frame = self.build_polaroid((int(width * 0.44), int(height * 0.8)))
        self.add(pygame.transform.rotozoom(frame, 4, 1), center=(int(width * 0.27), int(height * 0.53)))

        if self.qr_data:
            title = sticker_text((get_translated_text('qrcode') or '').upper(), (int(width * 0.42), int(height * 0.2)),
                                 LEMON, max_chars=14)
            self.add(title, topleft=(int(width * 0.54), int(height * 0.08)))
            card = pygame.Surface((int(height * 0.6), int(height * 0.6)), pygame.SRCALPHA)
            pygame.draw.rect(card, WHITE, card.get_rect(), border_radius=int(height * 0.04))
            code = qrcode_surface(self.qr_data, int(height * 0.5))
            card.blit(code, code.get_rect(center=card.get_rect().center))
            self.add(pygame.transform.rotozoom(card, -3, 1), center=(int(width * 0.75), int(height * 0.62)))
        else:
            text = sticker_text((self._text or '').upper(), (int(width * 0.4), int(height * 0.4)), LEMON,
                                angle=6, max_chars=10)
            self.add(text, center=(int(width * 0.75), int(height * 0.5)))
        self.build_wordmark()


class OopsBackground(TheBoexBackground):

    """Error view (shown 2 seconds before going back to the start).
    """

    def __init__(self):
        TheBoexBackground.__init__(self, "oops")

    def build(self):
        width, height = self._rect.size
        text = text_surface((self._text or '').upper(), (int(width * 0.8), int(height * 0.16)), WHITE)
        self.add(text, center=(width // 2, height // 2))
        self.build_wordmark()


class DeleteBackground(AnotherBackground):

    """Confirmation of the 'oops, delete' button: left deletes, right keeps."""

    yes_key = 'delete_yes'
    no_key = 'delete_no'

    def __init__(self, arrow_location=None, arrow_offset=0):
        AnotherBackground.__init__(self, arrow_location, arrow_offset, name="delete_confirm")


class DeletedBackground(ProcessingBackground):

    """The picture is deleted: yellow ground, big black text."""

    def __init__(self):
        TheBoexBackground.__init__(self, "deleted")  # pylint: disable=non-parent-init-called
