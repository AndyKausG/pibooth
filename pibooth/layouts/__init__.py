# -*- coding: utf-8 -*-

"""Print layouts described by template files.

A template is a JSON file describing a page (paper format, orientation) and
the elements drawn on it, in order: background, photo slots, texts and
decorations (frames, stickers, starbursts, confetti...). The positions are
fractions of the page width and height, so that a template fits several
resolutions and close paper formats.

The same templates are used by the box and by the customer portal: the
preview shown in the portal is the printed picture.

Example of element::

    {"type": "photo", "index": 0, "x": 0.08, "y": 0.06, "w": 0.84, "h": 0.4,
     "rotate": -3, "border": 0.02, "bottom": 0.06, "shadow": true}

The texts may hold variables (``{names}``, ``{date}``, ``{place}``,
``{age}``, ``{dateline}`` = date and place...) and the colors may be
variables too (``"{accent}"``); the template gives their default values in
``"defaults"``. An element with ``"if": "age"`` is drawn only when the
variable is given.
"""

import io
import os
import re
import json
import math
import random
import string
import os.path as osp

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from pibooth import fonts
from pibooth.layouts import faces
from pibooth.utils import LOGGER

TEMPLATES_DIR = osp.join(osp.dirname(osp.abspath(__file__)), 'templates')

# Paper formats in millimeters (portrait)
PAPERS = {'postcard': (100, 148)}


class _Variables(string.Formatter):

    """Formatter replacing the unknown variables by an empty string.
    """

    def __init__(self, values):
        super(_Variables, self).__init__()
        self.values = values

    def get_value(self, key, args, kwargs):
        return self.values.get(key, '')


def color(value, variables):
    """Return the RGB(A) tuple of a color given as '#RRGGBB(AA)' or as a
    variable ('{accent}').
    """
    value = _Variables(variables).format(value) if '{' in value else value
    value = value.lstrip('#')
    if len(value) not in (6, 8):
        raise ValueError("Invalid color '{}'".format(value))
    return tuple(int(value[i:i + 2], 16) for i in range(0, len(value), 2))


class Template(object):

    """A print layout.

    :attr name: unique name of the template
    :attr style: style it belongs to (wedding, birthday...)
    :attr captures: number of photos it holds
    :attr paper: paper format (key of ``PAPERS``)
    :attr orientation: 'portrait' or 'landscape'
    :attr defaults: default values of the variables
    :attr elements: list of the elements, in drawing order
    """

    def __init__(self, data):
        self.name = data['name']
        self.title = data.get('title', self.name)
        self.style = data['style']
        self.captures = int(data['captures'])
        self.paper = data.get('paper', 'postcard')
        self.orientation = data.get('orientation', 'portrait')
        self.defaults = data.get('defaults', {})
        self.elements = data['elements']
        if self.paper not in PAPERS:
            raise ValueError("Unknown paper '{}' in template '{}'".format(self.paper, self.name))
        photos = sorted({e['index'] for e in self.elements if e['type'] == 'photo'})
        if photos != list(range(self.captures)):
            raise ValueError("Template '{}' shall have photo slots 0 to {}".format(self.name, self.captures - 1))

    def __repr__(self):
        return "Template({}, {} photo(s))".format(self.name, self.captures)

    def size(self, dpi=300):
        """Return the page size in pixels.
        """
        width, height = (round(mm / 25.4 * dpi) for mm in PAPERS[self.paper])
        if self.orientation == 'landscape':
            width, height = height, width
        return width, height


def load_templates(dirs=None):
    """Load the templates of the given directories (the embedded ones by
    default). A template with the name of a previous one replaces it, so that
    a directory may override embedded templates.

    :return: list of templates
    """
    templates = {}
    for directory in dirs or [TEMPLATES_DIR]:
        if not osp.isdir(directory):
            continue
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith('.json'):
                continue
            path = osp.join(directory, filename)
            try:
                with open(path, encoding='utf-8') as fp:
                    data = json.load(fp)
                for item in data if isinstance(data, list) else [data]:
                    template = Template(item)
                    templates[template.name] = template
            except (OSError, ValueError, KeyError) as ex:
                LOGGER.error("Invalid layout template '%s': %s", path, ex)
    return list(templates.values())


def get_styles(templates):
    """Return the names of the available styles.
    """
    return sorted({template.style for template in templates})


def choose(templates, style, count, rnd=None):
    """Return a template of the style for ``count`` photos (for less photos if
    none holds exactly ``count``), picked at random among the candidates.

    :return: the template or None if the style has no template
    """
    candidates = [t for t in templates if t.style == style and t.captures <= count]
    if not candidates:
        return None
    best = max(t.captures for t in candidates)
    candidates = [t for t in candidates if t.captures == best]
    return (rnd or random).choice(candidates)


# --- Rendering ----------------------------------------------------------------


class Renderer(object):

    """Draw a template with the given photos and variables.
    """

    def __init__(self, template, photos, variables=None, dpi=300):
        self.template = template
        self.photos = photos
        self.variables = dict(template.defaults)
        self.variables.update({k: v for k, v in (variables or {}).items() if v not in (None, '')})
        match = re.search(r'\d{4}', str(self.variables.get('date', '')))
        if 'year' not in self.variables and match:
            self.variables['year'] = match.group(0)
        if 'dateline' not in self.variables:
            self.variables['dateline'] = ' · '.join(str(self.variables[key]) for key in ('date', 'place')
                                                    if self.variables.get(key))
        self.width, self.height = template.size(dpi)
        self.placed = {}  # Photo slot index: inner box on the page
        self.faces_on_page = {}  # Photo slot index: faces boxes on the page

    def box(self, element):
        """Return the (x, y, w, h) box of the element in pixels.
        """
        return (int(element.get('x', 0) * self.width), int(element.get('y', 0) * self.height),
                int(element.get('w', 1) * self.width), int(element.get('h', 1) * self.height))

    def color(self, value):
        return color(value, self.variables)

    def text(self, value):
        return _Variables(self.variables).format(value)

    @staticmethod
    def paste(page, tile, center, angle=0, shadow=False):
        """Paste an RGBA tile on the page, centered and rotated.
        """
        if angle:
            tile = tile.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        x, y = int(center[0] - tile.width / 2), int(center[1] - tile.height / 2)
        if shadow:
            alpha = tile.getchannel('A').point(lambda a: int(a * 0.35))
            blur = max(2, tile.width // 60)
            shade = Image.new('RGBA', tile.size, (0, 0, 0, 0))
            shade.putalpha(alpha)
            shade = shade.filter(ImageFilter.GaussianBlur(blur))
            page.alpha_composite(shade, (x + blur, y + blur * 2))
        page.alpha_composite(tile, (x, y))

    def render(self):
        """Return the picture (RGB PIL image).
        """
        page = Image.new('RGBA', (self.width, self.height), (255, 255, 255, 255))
        for element in self.template.elements:
            if element.get('if') and not self.variables.get(element['if']):
                continue  # Drawn only when the variable is given
            getattr(self, 'draw_' + element['type'])(page, element)
        return page.convert('RGB')

    # --- Elements -------------------------------------------------------------

    def draw_background(self, page, element):
        page.paste(self.color(element['color']), (0, 0, self.width, self.height))

    def draw_rect(self, page, element):
        x, y, w, h = self.box(element)
        tile = Image.new('RGBA', (max(1, w), max(1, h)), self.color(element['color']))
        radius = int(element.get('radius', 0) * self.width)
        if radius:
            mask = Image.new('L', tile.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
            tile.putalpha(mask)
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0))

    def draw_frame(self, page, element):
        x, y, w, h = self.box(element)
        width = max(1, int(element.get('width', 0.003) * self.width))
        ImageDraw.Draw(page).rectangle((x, y, x + w, y + h), outline=self.color(element['color']), width=width)

    def draw_circle(self, page, element):
        x, y, w, h = self.box(element)
        tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        outline = self.color(element['outline']) if element.get('outline') else None
        width = int(element.get('outline_width', 0.01) * self.width) if outline else 0
        ImageDraw.Draw(tile).ellipse((0, 0, w - 1, h - 1), fill=self.color(element['color']),
                                     outline=outline, width=width)
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0))

    def draw_line(self, page, element):
        width = max(1, int(element.get('width', 0.003) * self.width))
        points = [(element['x1'] * self.width, element['y1'] * self.height),
                  (element['x2'] * self.width, element['y2'] * self.height)]
        ImageDraw.Draw(page).line(points, fill=self.color(element['color']), width=width)

    def draw_dashes(self, page, element):
        """Dashed line (vertical when the box is higher than wide).
        """
        x, y, w, h = self.box(element)
        draw = ImageDraw.Draw(page)
        fill = self.color(element['color'])
        dash = max(2, int(element.get('dash', 0.012) * self.width))
        if h > w:
            for top in range(y, y + h, dash * 2):
                draw.rectangle((x, top, x + w, min(top + dash, y + h)), fill=fill)
        else:
            for left in range(x, x + w, dash * 2):
                draw.rectangle((left, y, min(left + dash, x + w), y + h), fill=fill)

    def draw_gradient(self, page, element):
        """Vertical gradient (from the top color to the bottom one).
        """
        x, y, w, h = self.box(element)
        top, bottom = self.color(element['top']), self.color(element['bottom'])
        top, bottom = top + (255,) * (4 - len(top)), bottom + (255,) * (4 - len(bottom))
        tile = Image.new('RGBA', (max(1, w), max(1, h)))
        draw = ImageDraw.Draw(tile)
        for row in range(h):
            ratio = row / max(1, h - 1)
            draw.line((0, row, w, row), fill=tuple(int(a + (b - a) * ratio) for a, b in zip(top, bottom)))
        page.alpha_composite(tile, (x, y))

    def draw_barcode(self, page, element):
        x, y, w, h = self.box(element)
        rnd = random.Random(element.get('seed', 3))
        draw = ImageDraw.Draw(page)
        fill = self.color(element['color'])
        unit = max(1, w // 60)
        left = x
        while left < x + w - 3 * unit:
            bar = unit * rnd.choice((1, 1, 2, 3))
            draw.rectangle((left, y, left + bar - 1, y + h), fill=fill)
            left += bar + unit * rnd.choice((1, 1, 2))

    def draw_image(self, page, element):
        """Picture file (a logo) given by a variable, fitted in the box.
        """
        path = self.text(element['path'])
        if not path or not osp.isfile(path):
            return
        x, y, w, h = self.box(element)
        with Image.open(path) as image:
            image = image.convert('RGBA')
            image.thumbnail((w, h), Image.Resampling.LANCZOS)
            tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            tile.alpha_composite(image, ((w - image.width) // 2, (h - image.height) // 2))
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0))

    def draw_starburst(self, page, element):
        x, y, w, h = self.box(element)
        points = element.get('points', 16)
        ratio = element.get('ratio', 0.8)
        tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        vertices = []
        for i in range(points * 2):
            r = 1 if i % 2 == 0 else ratio
            a = math.pi * i / points
            vertices.append((w / 2 + r * w / 2 * math.cos(a), h / 2 + r * h / 2 * math.sin(a)))
        ImageDraw.Draw(tile).polygon(vertices, fill=self.color(element['color']))
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0))

    def draw_rays(self, page, element):
        """Light rays from a point (x, y) over the whole page.
        """
        cx, cy = element.get('x', 0.5) * self.width, element.get('y', 0) * self.height
        count = element.get('count', 24)
        length = 2 * max(self.width, self.height)
        tile = Image.new('RGBA', page.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        for i in range(count):
            a1, a2 = 2 * math.pi * i / count, 2 * math.pi * (i + 0.5) / count
            draw.polygon([(cx, cy), (cx + length * math.cos(a1), cy + length * math.sin(a1)),
                          (cx + length * math.cos(a2), cy + length * math.sin(a2))], fill=self.color(element['color']))
        page.alpha_composite(tile)

    def draw_dots(self, page, element):
        step = max(4, int(element.get('step', 0.035) * self.width))
        radius = max(1, int(element.get('size', 0.002) * self.width))
        draw = ImageDraw.Draw(page)
        fill = self.color(element['color'])
        for y in range(step // 2, self.height, step):
            for x in range(step // 2, self.width, step):
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)

    def draw_confetti(self, page, element):
        x0, y0, w0, h0 = self.box(element)
        rnd = random.Random(element.get('seed', 1))
        colors = [self.color(value) for value in element['colors']]
        size = self.width * element.get('size', 0.018)
        for _ in range(element.get('count', 60)):
            w, h = int(size * rnd.uniform(0.5, 1)), int(size * rnd.uniform(1, 2))
            tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(tile)
            if rnd.random() < 0.3:
                draw.ellipse((0, 0, w - 1, w - 1), fill=rnd.choice(colors))
            else:
                draw.rectangle((0, 0, w, h), fill=rnd.choice(colors))
            self.paste(page, tile, (x0 + rnd.random() * w0, y0 + rnd.random() * h0), rnd.randint(0, 359))

    def draw_photo(self, page, element):
        x, y, w, h = self.box(element)
        border = int(element.get('border', 0) * self.width)
        bottom = int(element.get('bottom', 0) * self.width)
        inner = (max(1, w - 2 * border), max(1, h - 2 * border - bottom))
        original = self.photos[element['index']]
        source = original.convert('RGB')
        if element.get('crop'):  # Part of the photo: [x, y, w, h] fractions
            cx, cy, cw, ch = element['crop']
            source = source.crop((int(cx * source.width), int(cy * source.height),
                                  int((cx + cw) * source.width), int((cy + ch) * source.height)))
            photo = ImageOps.fit(source, inner, method=Image.Resampling.LANCZOS)
        else:  # Crop keeping the faces
            found = faces.detect(original) if element.get('faces', True) else []
            sx, sy, sw, sh = faces.crop_box(source.size, inner, found)
            photo = source.crop((sx, sy, sx + sw, sy + sh)).resize(inner, Image.Resampling.LANCZOS)
            if element['index'] not in self.placed:
                self.placed[element['index']] = (x + border, y + border, inner[0], inner[1])
                scale_x, scale_y = inner[0] / sw, inner[1] / sh
                self.faces_on_page[element['index']] = [
                    (x + border + (fx - sx) * scale_x, y + border + (fy - sy) * scale_y, fw * scale_x, fh * scale_y)
                    for fx, fy, fw, fh in found
                    if sx <= fx + fw / 2 <= sx + sw and sy <= fy + fh / 2 <= sy + sh]
        if element.get('effect') == 'grayscale':
            photo = ImageOps.grayscale(photo).convert('RGB')
        elif element.get('effect') == 'pop':  # Silkscreen: 3 flat colors
            gray = ImageOps.autocontrast(ImageOps.grayscale(photo), cutoff=2)
            gray = gray.point(lambda v: 0 if v < 80 else (128 if v < 165 else 255))
            dark, mid, light = (self.color(value)[:3] for value in element['colors'])
            photo = ImageOps.colorize(gray, dark, light, mid=mid)
        elif element.get('effect') == 'halftone':
            photo = self.halftone(photo, element)
        elif element.get('effect') == 'duotone':
            gray = ImageOps.autocontrast(ImageOps.grayscale(photo), cutoff=1)
            photo = ImageOps.colorize(gray, self.color(element.get('dark', '#111111'))[:3],
                                      self.color(element.get('tint', '{accent}'))[:3])
        tile = Image.new('RGBA', (w, h), self.color(element.get('border_color', '#FFFFFF')))
        tile.paste(photo, (border, border))
        radius = int(element.get('radius', 0) * self.width)
        if element.get('shape') == 'arch':  # Church window: half circle on top
            mask = Image.new('L', (w, h), 0)
            draw = ImageDraw.Draw(mask)
            draw.ellipse((0, 0, w - 1, w - 1), fill=255)
            draw.rectangle((0, w // 2, w - 1, h - 1), fill=255)
            tile.putalpha(mask)
        elif radius:
            mask = Image.new('L', (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
            tile.putalpha(mask)
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0), element.get('shadow', False))

    def halftone(self, photo, element):
        """Comic dots: dark dots on paper color, bigger where the photo is
        darker, over a lighter copy of the photo.
        """
        step = max(4, int(element.get('step', 0.012) * self.width))
        gray = ImageOps.autocontrast(ImageOps.grayscale(photo), cutoff=2)
        small = gray.resize((max(1, photo.width // step), max(1, photo.height // step)), Image.Resampling.BOX)
        tint = self.color(element.get('tint', '#FFFFFF'))[:3]
        base = ImageOps.colorize(gray, self.color(element.get('dark', '#1A1A1A'))[:3], tint)
        result = Image.blend(base, Image.new('RGB', photo.size, tint), 0.3)
        draw = ImageDraw.Draw(result)
        fill = self.color(element.get('dark', '#1A1A1A'))
        for y in range(small.height):
            for x in range(small.width):
                radius = (1 - small.getpixel((x, y)) / 255) ** 1.6 * step * 0.5
                if radius > 0.6:
                    cx, cy = x * step + step / 2, y * step + step / 2
                    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=fill)
        return result

    def bubble_place(self, element, size):
        """Return the bubble box (x, y, w, h) and the tail tip in pixels.

        The bubble is placed beside the faces of the photo given by
        ``anchor`` (index of a photo slot) and its tail points to the nearest
        mouth. Without face, it overlaps the top edge of the photo.
        """
        bw, bh = size
        px, py, pw, ph = self.placed[element['anchor']]
        faces = []
        for fx, fy, fw, fh in self.faces_on_page.get(element['anchor'], []):
            faces.append((fx - fw * 0.2, fy - fh * 0.2, fw * 1.4, fh * 1.6))
        margin = pw * 0.03
        border_top = py - bh * 0.3
        candidates = [(px + pw - bw - margin, py + margin), (px + margin, py + margin),
                      (px + pw - bw - margin, border_top), (px + margin, border_top),
                      (px + pw - bw - margin, py + ph - bh - margin), (px + margin, py + ph - bh - margin)]
        if not faces:
            x, y = candidates[2]
            return (x, y, bw, bh), (x + bw * 0.25, py + bh * 0.9)

        def overlap(box, face):
            dx = min(box[0] + bw, face[0] + face[2]) - max(box[0], face[0])
            dy = min(box[1] + bh, face[1] + face[3]) - max(box[1], face[1])
            return max(0, dx) * max(0, dy)

        def mouth(face):  # Expanded face box back to the mouth
            return face[0] + face[2] / 2, face[1] + face[3] * 0.62

        def score(pos):
            hidden = sum(overlap(pos, face) for face in faces)
            center = (pos[0] + bw / 2, pos[1] + bh / 2)
            distance = min(math.dist(center, mouth(face)) for face in faces)
            return hidden * 1000 + distance

        x, y = min(candidates, key=score)
        center = (x + bw / 2, y + bh / 2)
        target = min((mouth(face) for face in faces), key=lambda m: math.dist(center, m))
        dist = math.dist(center, target)
        # Tip stops before the face, tail length limited
        length = min(max(bh * 0.75, dist - faces[0][2] * 0.45), bh * 1.4)
        tip = (center[0] + (target[0] - center[0]) / max(dist, 1) * length,
               center[1] + (target[1] - center[1]) / max(dist, 1) * length)
        return (x, y, bw, bh), tip

    def draw_bubble(self, page, element):
        """Speech bubble with a text. With ``anchor`` (photo slot index), it is
        placed beside the faces of the photo, else at the box of the element.
        """
        if element.get('anchor') is not None and element['anchor'] in self.placed:
            _, _, w, h = self.box(element)
            (x, y, w, h), tip = self.bubble_place(element, (w, h))
        else:
            x, y, w, h = self.box(element)
            tip = (element.get('tail_x', 0.2) * self.width, element.get('tail_y', 0.3) * self.height)
        outline = max(2, int(element.get('outline_width', 0.006) * self.width))
        fill, ink = self.color(element.get('color', '#FFFFFF')), self.color(element.get('outline', '#111111'))
        cx, cy = x + w / 2, y + h / 2
        dist = max(1, math.dist((cx, cy), tip))
        dx, dy = (tip[0] - cx) / dist, (tip[1] - cy) / dist
        # Base of the tail inside the ellipse, perpendicular to its direction
        radius = 1 / math.sqrt((dx / (w / 2)) ** 2 + (dy / (h / 2)) ** 2)
        bx, by = cx + dx * radius * 0.6, cy + dy * radius * 0.6
        half = w * 0.07
        base1, base2 = (bx - dy * half, by + dx * half), (bx + dy * half, by - dx * half)
        draw = ImageDraw.Draw(page)
        draw.polygon([base1, tip, base2], fill=fill, outline=ink, width=outline)
        draw.ellipse((x, y, x + w, y + h), fill=fill, outline=ink, width=outline)
        shrink = outline * 1.6
        inner = [(base1[0] + dy * shrink, base1[1] - dx * shrink),
                 (tip[0] - dx * shrink * 2.5, tip[1] - dy * shrink * 2.5),
                 (base2[0] - dy * shrink, base2[1] + dx * shrink)]
        draw.polygon(inner, fill=fill)
        if element.get('text'):
            self.draw_text(page, {'text': element['text'], 'font': element.get('font', 'Bangers-Regular'),
                                  'color': element.get('text_color', '#111111'), 'rotate': element.get('rotate', -4),
                                  'x': (x + w * 0.17) / self.width, 'y': (y + h * 0.2) / self.height,
                                  'w': w * 0.66 / self.width, 'h': h * 0.6 / self.height})

    def draw_text(self, page, element):
        text = self.text(element['text'])
        if element.get('upper'):
            text = text.upper()
        if not text.strip():
            return
        x, y, w, h = self.box(element)
        lines = text.splitlines()
        font = fonts.get_pil_font(max(lines, key=len), fonts.get_filename(element.get('font', 'Anton-Regular')),
                                  w, h / len(lines))
        tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        line_h = h / len(lines)
        align = element.get('align', 'center')
        for i, line in enumerate(lines):
            left, top, right, bottom = draw.textbbox((0, 0), line, font=font)
            if align == 'left':
                tx = -left
            elif align == 'right':
                tx = w - right
            else:
                tx = (w - (right - left)) / 2 - left
            ty = i * line_h + (line_h - (bottom - top)) / 2 - top
            draw.text((tx, ty), line, font=font, fill=self.color(element.get('color', '#000000')))
        self.paste(page, tile, (x + w / 2, y + h / 2), element.get('rotate', 0))


def render(template, photos, variables=None, dpi=300):
    """Return the picture of the template filled with the photos (RGB PIL
    image).

    :param template: template to draw
    :param photos: PIL images, at least ``template.captures`` of them
    :param variables: values of the text variables
    :param dpi: resolution of the picture
    """
    if len(photos) < template.captures:
        raise ValueError("Template '{}' needs {} photos ({} given)".format(
            template.name, template.captures, len(photos)))
    return Renderer(template, photos, variables, dpi).render()


def save(image, filename, dpi=300):
    """Save the picture as JPEG with the resolution of the print.
    """
    buffer = io.BytesIO()
    image.save(buffer, 'JPEG', quality=95, dpi=(dpi, dpi))
    with open(filename, 'wb') as fp:
        fp.write(buffer.getvalue())
