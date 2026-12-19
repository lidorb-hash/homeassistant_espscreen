"""The candidate Hebrew font assets cover the text needed before a Hebrew screen is enabled.

Glyph coverage alone does not prove RTL rendering (docs/open-issues/hebrew-text-rendering.md).
"""
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
# The 22 letters, five final forms, Hebrew punctuation and Israeli currency sign.
HEBREW = ''.join(chr(code) for code in range(0x05D0, 0x05EB)) + '\u05f3\u05f4\u20aa'


class HebrewFonts(unittest.TestCase):
    def test_both_weights_cover_hebrew_letters_and_punctuation(self):
        for weight in ('Regular', 'Bold'):
            path = ROOT / 'fonts' / f'NotoSansHebrew-{weight}.ttf'
            with self.subTest(weight=weight), TTFont(path) as font:
                cmap = font.getBestCmap()
                missing = [f'U+{ord(char):04X}' for char in HEBREW
                           if cmap.get(ord(char), '.notdef') == '.notdef']
                self.assertEqual(missing, [], f'{path.name} lacks Hebrew characters: {missing}')
