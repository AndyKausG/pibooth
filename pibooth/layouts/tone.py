# -*- coding: utf-8 -*-

"""Tone corrections: exposure from the faces, failed (black) captures and
adjustments for the printer.

The original captures are never modified: the corrections are applied to
the pictures built for the print and the gallery.
"""

import math

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

from pibooth import fonts

TARGET = 0.5  # Wanted brightness of the faces (0 to 1)
MAX_GAMMA = 2.0  # About +/- 1 stop


def brightness(image, faces=None):
    """Return the brightness (0 to 1) of the faces, or of the center of the
    picture without faces.
    """
    gray = image.convert('L')
    if faces:
        values = [ImageStat.Stat(gray.crop((x, y, x + w, y + h))).mean[0] for x, y, w, h in faces[:4]]
        return sum(values) / len(values) / 255
    width, height = gray.size
    center = gray.crop((width // 4, height // 6, width * 3 // 4, height * 5 // 6))
    return ImageStat.Stat(center).mean[0] / 255


def correction_gamma(level, target=TARGET):
    """Return the gamma bringing the brightness level to the target, limited
    to about one stop.
    """
    level = min(max(level, 0.02), 0.98)
    gamma = math.log(target) / math.log(level)
    return min(max(gamma, 1 / MAX_GAMMA), MAX_GAMMA)


def apply_gamma(image, gamma):
    """Apply a gamma to the picture (gamma < 1 brightens).
    """
    if abs(gamma - 1) < 0.02:
        return image
    table = [int(round(255 * (i / 255) ** gamma)) for i in range(256)]
    return image.convert('RGB').point(table * 3)


def auto_exposure(image, faces=None, strength=1.0):
    """Return the picture with the exposure of the faces corrected.

    :param strength: 0 (no change) to 1 (full correction)
    """
    gamma = correction_gamma(brightness(image, faces))
    return apply_gamma(image, 1 + (gamma - 1) * strength)


def is_dark(image, threshold=0.06):
    """Return True if the picture is nearly black (flash not fired).
    """
    small = image.convert('L').resize((64, 64))
    histogram = small.histogram()
    bright = sum(histogram[int(255 * threshold * 4):])
    return ImageStat.Stat(small).mean[0] / 255 < threshold and bright < 64 * 64 * 0.02


def print_adjust(image, gamma=1.0, saturation=1.0, sharpen=0.0):
    """Return the picture adjusted for a printer (dye sublimation printers
    usually print darker than the screen).
    """
    image = apply_gamma(image.convert('RGB'), gamma)
    if abs(saturation - 1) > 0.01:
        image = ImageEnhance.Color(image).enhance(saturation)
    if sharpen > 0:
        image = image.filter(ImageFilter.UnsharpMask(radius=2, percent=int(sharpen * 100), threshold=2))
    return image


TEST_GAMMAS = (1.0, 0.9, 0.8)
TEST_SATURATIONS = (1.0, 1.15, 1.3)


def test_sheet(photo, size=(1181, 1748)):
    """Return a print test sheet: the photo with several gammas (rows) and
    saturations (columns), and a gray scale, to choose the printer settings.
    """
    sheet = Image.new('RGB', size, (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    width, height = size
    margin = width // 24
    label_h = height // 40
    font = fonts.get_pil_font('gamma 0.8 / saturation 1.30', fonts.get_filename('Anton-Regular'),
                              width // 3 - margin, label_h)
    cell_w = (width - margin * 4) // 3
    cell_h = int((height - margin * 5 - label_h * 6) * 0.86) // 3
    thumb = ImageOps.fit(photo.convert('RGB'), (cell_w, cell_h), method=Image.Resampling.LANCZOS)
    for row, gamma in enumerate(TEST_GAMMAS):
        for col, saturation in enumerate(TEST_SATURATIONS):
            x = margin + col * (cell_w + margin)
            y = margin + row * (cell_h + label_h * 2 + margin // 2)
            sheet.paste(print_adjust(thumb, gamma, saturation), (x, y))
            draw.text((x, y + cell_h + label_h // 3), "gamma {} / saturation {:.2f}".format(gamma, saturation),
                      font=font, fill=(0, 0, 0))
    top = margin + 3 * (cell_h + label_h * 2 + margin // 2)
    steps = 12
    step_w = (width - 2 * margin) // steps
    for row, gamma in enumerate(TEST_GAMMAS):
        y = top + row * (label_h + margin // 3)
        for i in range(steps):
            level = int(255 * i / (steps - 1))
            value = int(round(255 * (level / 255) ** gamma))
            draw.rectangle((margin + i * step_w, y, margin + (i + 1) * step_w - 1, y + label_h), fill=(value,) * 3)
    return sheet
