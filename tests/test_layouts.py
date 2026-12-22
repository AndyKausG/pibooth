# -*- coding: utf-8 -*-

import json
import pytest
from PIL import Image
from pibooth import layouts


@pytest.fixture(scope='module')
def templates():
    return layouts.load_templates()


@pytest.fixture(scope='module')
def photos():
    colors = ((200, 30, 30), (30, 200, 30), (30, 30, 200), (200, 200, 30))
    return [Image.new('RGB', (600, 400), color) for color in colors]


def test_embedded_templates(templates):
    styles = ('hochzeit', 'geburtstag', 'kindergeburtstag', 'konfirmation', 'weihnachten', 'party', 'magazin',
              'konzert', 'firma', 'popart', 'comic', 'kontaktabzug', 'destijl')
    assert set(styles) <= set(layouts.get_styles(templates))
    for style in styles:
        assert sorted(t.captures for t in templates if t.style == style) == [1, 2, 3, 4]


@pytest.mark.parametrize('count', [1, 2, 3, 4])
def test_render_every_template(templates, photos, count):
    for template in [t for t in templates if t.captures == count]:
        image = layouts.render(template, photos[:count], {'names': 'Anna & Ben', 'age': '30'}, dpi=100)
        assert image.size == template.size(100)
        assert image.mode == 'RGB'


def test_postcard_size_at_300_dpi(templates):
    assert templates[0].size() == (1181, 1748)


def test_choose_by_number_of_photos(templates):
    assert layouts.choose(templates, 'hochzeit', 3).captures == 3
    assert layouts.choose(templates, 'hochzeit', 9).captures == 4, "The biggest template fitting"
    assert layouts.choose(templates, 'unknown', 2) is None


def test_not_enough_photos(templates, photos):
    template = layouts.choose(templates, 'party', 4)
    with pytest.raises(ValueError):
        layouts.render(template, photos[:2])


def _template(tmpdir, elements, captures=1, **extra):
    data = dict({'name': 'test', 'style': 'test', 'captures': captures, 'elements': elements}, **extra)
    tmpdir.join('test.json').write(json.dumps(data))
    return layouts.load_templates([str(tmpdir)])[0]


def test_variables_and_conditions(tmpdir, photos):
    template = _template(tmpdir, [
        {'type': 'background', 'color': '{accent}'},
        {'type': 'photo', 'index': 0, 'x': 0.5, 'y': 0.5, 'w': 0.5, 'h': 0.5},
        {'type': 'rect', 'x': 0, 'y': 0, 'w': 0.2, 'h': 0.2, 'color': '#000000', 'if': 'age'},
    ], defaults={'accent': '#FF0000'})
    image = layouts.render(template, photos, dpi=50)
    assert image.getpixel((2, 2)) == (255, 0, 0), "Drawn without age: the rect is skipped"
    image = layouts.render(template, photos, {'age': '6', 'accent': '#00FF00'}, dpi=50)
    assert image.getpixel((2, 2)) == (0, 0, 0)
    assert image.getpixel((2, image.height - 2)) == (0, 255, 0)


def test_dateline(tmpdir, photos):
    renderer = layouts.Renderer(_template(tmpdir, [{'type': 'photo', 'index': 0}]), photos,
                                {'date': '24.05.2027', 'place': 'Esslingen'})
    assert renderer.variables['dateline'] == '24.05.2027 · Esslingen'
    renderer = layouts.Renderer(renderer.template, photos, {'date': '24.05.2027'})
    assert renderer.variables['dateline'] == '24.05.2027'


def test_invalid_template_is_skipped(tmpdir):
    tmpdir.join('bad.json').write('{"name": "bad", "style": "x", "captures": 2, "elements": []}')
    assert layouts.load_templates([str(tmpdir)]) == []


def test_directory_overrides_embedded_template(tmpdir):
    data = {'name': 'party-1', 'style': 'party', 'captures': 1, 'title': 'Mine',
            'elements': [{'type': 'photo', 'index': 0}]}
    tmpdir.join('mine.json').write(json.dumps(data))
    templates = layouts.load_templates([layouts.TEMPLATES_DIR, str(tmpdir)])
    assert [t.title for t in templates if t.name == 'party-1'] == ['Mine']


def test_save(tmpdir, templates, photos):
    filename = str(tmpdir.join('picture.jpg'))
    layouts.save(layouts.render(templates[0], photos, dpi=100), filename)
    with Image.open(filename) as image:
        assert image.info['dpi'] == (300, 300)


def test_year_and_logo(tmpdir, photos):
    logo = str(tmpdir.join('logo.png'))
    Image.new('RGBA', (40, 20), (0, 0, 255, 255)).save(logo)
    template = _template(tmpdir, [
        {'type': 'background', 'color': '#FFFFFF'},
        {'type': 'photo', 'index': 0, 'x': 0.5, 'y': 0.5, 'w': 0.5, 'h': 0.5, 'effect': 'duotone', 'tint': '#FF0000'},
        {'type': 'image', 'path': '{logo}', 'x': 0, 'y': 0, 'w': 0.4, 'h': 0.2},
    ])
    renderer = layouts.Renderer(template, photos, {'date': '24.05.2027', 'logo': logo}, dpi=50)
    assert renderer.variables['year'] == '2027'
    image = renderer.render()
    assert image.getpixel((int(image.width * 0.2), int(image.height * 0.1))) == (0, 0, 255)
    # Missing logo file: nothing drawn, no error
    layouts.render(template, photos, {'logo': str(tmpdir.join('missing.png'))}, dpi=50)


def test_collage_from_one_photo(templates, photos):
    assert layouts.choose(templates, 'collage', 4).captures == 2
    template = layouts.choose(templates, 'collage', 1)
    assert len([e for e in template.elements if e['type'] == 'photo']) > 4, "Pieces of the same photo"
    layouts.render(template, photos, dpi=60)


def test_popart_repeats_one_photo(templates):
    template = layouts.choose(templates, 'popart', 1)
    assert {e['index'] for e in template.elements if e['type'] == 'photo'} == {0}


def test_crop_box_without_faces():
    from pibooth.layouts import faces
    assert faces.crop_box((400, 200), (100, 100), []) == (100, 0, 200, 200)


def test_crop_box_follows_faces():
    from pibooth.layouts import faces
    x, _, w, _ = faces.crop_box((400, 200), (100, 100), [(330, 40, 40, 40)])
    assert (x, w) == (200, 200), "Shifted to the right, inside the photo"
    _, y, _, h = faces.crop_box((200, 400), (100, 100), [(80, 20, 40, 40)])
    assert (y, h) == (0, 200), "Face at the top: crop at the top"


def test_bubble_beside_the_face(tmpdir, photos, monkeypatch):
    from pibooth.layouts import faces
    template = _template(tmpdir, [
        {'type': 'photo', 'index': 0, 'x': 0, 'y': 0.2, 'w': 1, 'h': 0.6},
        {'type': 'bubble', 'anchor': 0, 'x': 0, 'y': 0, 'w': 0.3, 'h': 0.1, 'text': 'WOW!'}])
    # Face at the top right of the photo: the bubble goes to the left
    monkeypatch.setattr(faces, 'detect', lambda image: [(450, 20, 80, 80)])
    renderer = layouts.Renderer(template, photos, dpi=50)
    renderer.render()
    box, tip = renderer.bubble_place(template.elements[1], (60, 35))
    face = renderer.faces_on_page[0][0]
    assert box[0] + box[2] < face[0], "Not over the face"
    assert tip[0] > box[0] + box[2] / 2, "Tail toward the face"


def test_bubble_fallback_without_face(tmpdir, photos, monkeypatch):
    from pibooth.layouts import faces
    template = _template(tmpdir, [
        {'type': 'photo', 'index': 0, 'x': 0, 'y': 0.2, 'w': 1, 'h': 0.6},
        {'type': 'bubble', 'anchor': 0, 'x': 0, 'y': 0, 'w': 0.3, 'h': 0.1}])
    monkeypatch.setattr(faces, 'detect', lambda image: [])
    renderer = layouts.Renderer(template, photos, dpi=50)
    renderer.render()
    box, _ = renderer.bubble_place(template.elements[1], (60, 35))
    top = renderer.placed[0][1]
    assert box[1] < top < box[1] + box[3], "Overlapping the top edge of the photo"


def test_detect_without_opencv(monkeypatch, photos):
    from pibooth.layouts import faces
    monkeypatch.setattr(faces, 'cv2', None)
    assert faces.detect(photos[0]) == []


@pytest.mark.skipif(not __import__('pibooth.layouts.faces', fromlist=['x']).available(), reason="No OpenCV")
def test_detect_real_faces():
    import os
    from pibooth.layouts import faces
    path = os.path.join(os.path.dirname(__file__), 'captures', 'landscape')
    with Image.open(os.path.join(path, sorted(f for f in os.listdir(path) if f.startswith('capture'))[1])) as image:
        image.load()
        assert len(faces.detect(image)) >= 2


def test_auto_exposure_brightens_dark_faces():
    from pibooth.layouts import tone
    image = Image.new('RGB', (200, 200), (40, 40, 40))
    corrected = tone.auto_exposure(image, [(50, 50, 100, 100)])
    level = tone.brightness(corrected, [(50, 50, 100, 100)])
    assert 0.25 < level < 0.6, "Brighter, limited to about one stop"
    assert tone.auto_exposure(Image.new('RGB', (50, 50), (128, 128, 128))).getpixel((0, 0))[0] in range(124, 133)


def test_dark_capture():
    from pibooth.layouts import tone
    assert tone.is_dark(Image.new('RGB', (100, 100), (5, 5, 5)))
    assert not tone.is_dark(Image.new('RGB', (100, 100), (90, 80, 70)))
    image = Image.new('RGB', (100, 100), (5, 5, 5))
    image.paste((250, 250, 250), (0, 0, 40, 40))  # Dark background, lit people
    assert not tone.is_dark(image)


def test_print_adjust_and_test_sheet():
    from pibooth.layouts import tone
    image = Image.new('RGB', (100, 100), (100, 60, 40))
    assert tone.print_adjust(image, 0.8).getpixel((0, 0))[0] > 100
    assert tone.print_adjust(image, 1.0, 1.0, 0.0).getpixel((0, 0)) == (100, 60, 40)
    assert tone.test_sheet(image).size == (1181, 1748)
