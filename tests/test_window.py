# -*- coding: utf-8 -*-

import os
import pytest
import pygame
from pibooth.view.window import PiWindow


WIN = PiWindow("Test", debug=True)


def loop(func, *args, **kwargs):
    fps = 40
    clock = pygame.time.Clock()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                WIN.drop_cache()
                return
            if event.type == pygame.VIDEORESIZE:
                WIN.resize(event.size)

        func(*args, **kwargs)

        pygame.display.update()
        clock.tick(fps)

        if os.environ.get('SDL_VIDEODRIVER') == "dummy":
            # Automatic tests without video device available
            break


def test_oops(init):
    loop(WIN.show_oops)


def test_intro(init):
    loop(WIN.show_intro)


def test_intro_portrait(init, captures_portrait):
    loop(WIN.show_intro, captures_portrait[0])


def test_intro_landscape(init, captures_landscape):
    loop(WIN.show_intro, captures_landscape[0])


@pytest.mark.parametrize('choices', [(1, 2), (1, 3), (1, 4)])
def test_choice(init, choices):
    loop(WIN.show_choice, choices)


@pytest.mark.parametrize('selected', [1, 2, 3, 4])
def test_choice_selected(init, selected):
    loop(WIN.show_choice, (0, 0), selected)


@pytest.mark.parametrize('arrows', ['bottom', 'top', 'hidden', 'touchscreen'])
def test_another(init, arrows):
    WIN.arrow_location = arrows
    try:
        loop(WIN.show_another)
    finally:
        WIN.arrow_location = 'bottom'


def test_preview(init):
    loop(WIN.set_capture_number, 3, 5)


def test_work_in_progress(init):
    loop(WIN.show_work_in_progress)


def test_print(init):
    loop(WIN.show_print)


def test_print_portrait(init, captures_portrait):
    loop(WIN.show_print, captures_portrait[0])


def test_print_landscape(init, captures_landscape):
    loop(WIN.show_print, captures_landscape[0])


def test_finished(init):
    loop(WIN.show_finished)


def test_finished_portrait(init, captures_portrait):
    loop(WIN.show_finished, captures_portrait[0])


def test_finished_landscape(init, captures_landscape):
    loop(WIN.show_finished, captures_landscape[0])


def test_kiosk_window_is_always_fullscreen(monkeypatch):
    monkeypatch.setattr(pygame.display, 'get_driver', lambda: 'kmsdrm')
    win = PiWindow("Kiosk", (400, 300))
    assert win.is_fullscreen
    assert win.surface.get_flags() & pygame.FULLSCREEN
    win.toggle_fullscreen()  # No window to go back to
    assert win.is_fullscreen


@pytest.fixture(params=['theboex', 'theboex-box', 'theboex-comic'])
def theboex_win(init, request):
    win = PiWindow("TheBoex", (800, 480))
    win.set_theme(request.param)
    yield win
    win.set_theme('pibooth')


@pytest.mark.parametrize('view', ['show_oops', 'show_intro', 'show_another', 'show_work_in_progress',
                                  'show_finished'])
def test_theboex_views(theboex_win, view):
    getattr(theboex_win, view)()
    assert type(theboex_win._current_background).__module__.startswith('pibooth.view.theboex')


def test_theboex_intro_with_picture(theboex_win, captures_portrait):
    theboex_win.show_intro(captures_portrait[0], with_print=True)


def test_theboex_falls_back_to_default_views(theboex_win):
    theboex_win.show_choice((1, 4))  # Not drawn by the theme: default view
    assert type(theboex_win._current_background).__module__ == 'pibooth.view.background'


def test_unknown_theme(init):
    with pytest.raises(ValueError):
        WIN.set_theme('rainbow')


def test_qrcode_default_theme(init):
    loop(WIN.show_qrcode, 'https://s.theboex.de/abc')


def test_qrcode_theboex_keeps_one_view_in_cache(theboex_win):
    for token in ('a', 'b', 'c'):
        theboex_win.show_qrcode('https://s.theboex.de/' + token)
    keys = [key for key in theboex_win._buffered_images
            if isinstance(key, str) and key.startswith('QrCodeBackground(')]
    assert keys == ['QrCodeBackground(https://s.theboex.de/c)']


def test_theboex_capture_view(theboex_win):
    theboex_win.set_capture_number(1, 3)


@pytest.mark.parametrize('qr_data', [None, 'https://s.theboex.de/abc'])
def test_theboex_result_view(theboex_win, captures_portrait, qr_data):
    theboex_win.show_finished(captures_portrait[0], qr_data)
    if theboex_win.views.name == 'theboex':
        assert type(theboex_win._current_background).__name__ == 'ResultBackground'
    theboex_win.show_finished(captures_portrait[1], qr_data)
    keys = [key for key in theboex_win._buffered_images
            if isinstance(key, str) and key.startswith('ResultBackground(')]
    assert len(keys) <= 1, "Only the last result view shall be kept"


def test_default_finished_view_ignores_qrcode(init, captures_portrait):
    loop(WIN.show_finished, captures_portrait[0], 'https://s.theboex.de/abc')


def test_delete_button_and_confirmation(init):
    WIN.show_finished()
    assert WIN.delete_button is None
    WIN.show_delete_button("Ups, löschen")
    width, _ = WIN.surface.get_size()
    assert WIN.delete_button.right < width and WIN.delete_button.top < 60
    WIN.update()
    assert WIN.delete_button is not None, "Kept when the same view is repainted"
    WIN.show_delete_confirm()
    assert WIN.delete_button is None, "Removed with the view"
    WIN.show_deleted()
