# -*- coding: utf-8 -*-

import random
from pibooth import language
from pibooth.language import pick_variant
from pibooth.view import background


def test_text_without_variant_is_unchanged():
    assert pick_variant("Smile !") == "Smile !"
    assert pick_variant("Please\nforget this\nphoto") == "Please\nforget this\nphoto"


def test_variants_are_picked_at_random():
    random.seed(0)
    picked = {pick_variant("Cheese!| Smile! |Say cheese!") for _ in range(100)}
    assert picked == {"Cheese!", "Smile!", "Say cheese!"}


def test_empty_variants_are_ignored():
    assert pick_variant("|Smile!||") == "Smile!"
    assert pick_variant("") == ""


def test_view_keeps_its_variant(init):
    language.CURRENT = 'de'
    try:
        views = [background.AnotherBackground() for _ in range(50)]
        texts = {view._text for view in views}
        assert len(texts) > 1, "The variants shall be used"
        assert all(str(view).endswith(":{})".format(view._text)) for view in views), \
            "Each variant shall have its own entry in the window cache"
    finally:
        language.CURRENT = 'en'
