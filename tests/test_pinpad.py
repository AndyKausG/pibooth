# -*- coding: utf-8 -*-

import pygame
import pytest
from pibooth.view.window import PiWindow
from pibooth.view.pinpad import PinPad, GRANTED, CANCELLED

WIN = PiWindow("Test", (800, 480))


def _key(char):
    return pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(char) if char.isdigit() else 0,
                              unicode=char, mod=0, scancode=0, window=None)


def _type(pad, digits):
    result = None
    for char in digits:
        result = pad.process([_key(char)])
    return result


def _touch(pad, key):
    """Touch the center of a key of the pad (drawn by a first process call)."""
    rect = pad._keys_rects[key]
    width, height = WIN.surface.get_size()
    event = pygame.event.Event(pygame.FINGERUP, x=rect.centerx / width, y=rect.centery / height,
                               finger_id=0, touch_id=0, dx=0, dy=0, pressure=0, window=None)
    return pad.process([event])


def test_pin_shall_be_digits():
    with pytest.raises(ValueError):
        PinPad(WIN, '12a4')
    with pytest.raises(ValueError):
        PinPad(WIN, '')


def test_right_pin_on_keyboard(init):
    pad = PinPad(WIN, '2468')
    assert _type(pad, '246') is None
    assert _type(pad, '8') == GRANTED


def test_right_pin_on_touchscreen(init):
    pad = PinPad(WIN, '1590')
    pad.draw()
    results = [_touch(pad, key) for key in '1590']
    assert results == [None, None, None, GRANTED]


def test_delete_last_digit(init):
    pad = PinPad(WIN, '1234')
    pad.draw()
    _type(pad, '129')
    assert _touch(pad, '<') is None
    assert pad.entered == '12'
    assert _type(pad, '34') == GRANTED


def test_cancel_key(init):
    pad = PinPad(WIN, '1234')
    pad.draw()
    assert _touch(pad, 'x') == CANCELLED


def test_too_many_wrong_pins(init):
    pad = PinPad(WIN, '1234', max_attempts=3)
    assert _type(pad, '0000') is None and pad.wrong
    assert _type(pad, '1111') is None
    assert _type(pad, '2222') == CANCELLED
    assert pad.attempts == 3


def test_no_input_cancels(init):
    pad = PinPad(WIN, '1234', timeout=0)
    assert pad.process([]) == CANCELLED


def test_mouse_event_of_a_touch_is_not_counted_twice(init):
    pad = PinPad(WIN, '11')
    pad.draw()
    rect = pad._keys_rects['1']
    mouse = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=rect.center, touch=True, window=None)
    assert pad.process([mouse]) is None
    assert pad.entered == ''
