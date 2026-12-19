"""Hebrew is still a draft: test the real readers without making it selectable."""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'screen_manager' / 'translations'
DRAFT = FOLDER / 'drafts' / 'he.json'
sys.path.insert(0, str(ROOT / 'screen_manager' / 'app'))
import i18n


def load_tool():
    spec = importlib.util.spec_from_file_location('i18n_tool', ROOT / 'tools' / 'i18n.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


TOOL = load_tool()
GEN = TOOL.generator()


class HebrewDraft(unittest.TestCase):
    def setUp(self):
        self.english = json.loads((FOLDER / 'en.json').read_text(encoding='utf-8'))
        self.draft = json.loads(DRAFT.read_text(encoding='utf-8'))

    def test_draft_is_not_selectable(self):
        self.assertFalse(self.draft['_meta']['checked'])
        self.assertNotIn('he', GEN.languages())
        self.assertEqual(GEN.resolve('he'), 'en')
        self.assertEqual(i18n.Translations().resolve('he'), 'en')

    def test_all_screen_strings_have_the_right_placeholders_and_glyphs(self):
        source = dict(GEN.screen_pairs(self.english))
        hebrew = dict(GEN.screen_pairs(self.draft))
        self.assertEqual(source.keys(), hebrew.keys())
        allowed = TOOL.font_letters() | TOOL.script_letters('hebrew') | {'\n'}
        self.assertTrue(TOOL.font_letters())
        for key, original in source.items():
            with self.subTest(key=key):
                text = hebrew[key]
                self.assertTrue(text)
                full_key = 'screen.' + key
                placeholders = set(TOOL.PLACEHOLDER.findall(text))
                if full_key in TOOL.EITHER_PLACEHOLDER:
                    self.assertLessEqual(placeholders, TOOL.EITHER_PLACEHOLDER[full_key])
                    self.assertTrue({'day', 'month'} <= placeholders)
                else:
                    self.assertEqual(placeholders, set(TOOL.PLACEHOLDER.findall(original)))
                self.assertEqual(len(text.split('|')), 3 if ' | ' in original else 1)
                self.assertEqual(set(TOOL.PLACEHOLDER.sub('', text).replace('|', '')) - allowed, set())
                if key.startswith('date.weekdays_min.'):
                    self.assertLessEqual(len(text), 2)
        self.assertEqual(len(set(self.draft['screen']['date']['weekdays_min'])), 7)

    def test_all_addon_strings_have_the_right_placeholders_and_forms(self):
        source = dict(GEN.flatten(self.english['addon']))
        hebrew = dict(GEN.flatten(self.draft['addon']))
        self.assertEqual(source.keys(), hebrew.keys())
        allowed = TOOL.font_letters() | TOOL.script_letters('hebrew') | {'\n'}
        for key, original in source.items():
            with self.subTest(key=key):
                text = hebrew[key]
                self.assertTrue(text)
                self.assertEqual(set(TOOL.PLACEHOLDER.findall(text)), set(TOOL.PLACEHOLDER.findall(original)))
                self.assertEqual(len(text.split('|')), 3 if ' | ' in original else 1)
                # Backticked field identifiers in help are instructions, not translated prose.
                self.assertEqual(set(re.findall(r'`([^`]+)`', text)), set(re.findall(r'`([^`]+)`', original)))
                if key.startswith('screen.'):
                    self.assertEqual(set(TOOL.PLACEHOLDER.sub('', text).replace('|', '')) - allowed, set())

    def test_editor_draft_covers_all_groups_with_valid_message_syntax(self):
        # Once complete, the Hebrew draft must not silently fall back to missing English messages.
        source = self.english['editor']
        hebrew = self.draft['editor']
        self.assertTrue(hebrew)
        self.assertEqual(hebrew.keys(), source.keys())
        for group, messages in hebrew.items():
            original = dict(GEN.flatten(source[group]))
            translated = dict(GEN.flatten(messages))
            self.assertEqual(original.keys(), translated.keys(), group)
            for key, english in original.items():
                with self.subTest(group=group, key=key):
                    text = translated[key]
                    self.assertTrue(text)
                    self.assertEqual(set(TOOL.PLACEHOLDER.findall(text)), set(TOOL.PLACEHOLDER.findall(english)))
                    self.assertEqual(len(text.split('|')), 3 if ' | ' in english else 1)
                    self.assertEqual(set(re.findall(r'`([^`]+)`', text)), set(re.findall(r'`([^`]+)`', english)))
                    # Same reserved-character check as tools/i18n.py for Vue I18n.
                    self.assertEqual(re.findall(r"\{'[^']*'\}", text),
                                     re.findall(r"\{'[^']*'\}", english))
                    literal = re.sub(r"\{'[^']*'\}", '', TOOL.PLACEHOLDER.sub('', text))
                    self.assertIsNone(re.search(r"[{}@]", literal))

    def test_tile_widths_use_the_fallback_font(self):
        width = TOOL.text_width()
        if width is None:
            self.skipTest('Pillow is not installed')
        strings = dict(GEN.flatten(self.draft))
        for key, boards in TOOL.TILE_LINES.items():
            text = strings[key]
            for name, sample in TOOL.TILE_SAMPLES.items():
                text = text.replace('{' + name + '}', sample)
            for board, (size, room) in boards.items():
                with self.subTest(key=key, board=board):
                    self.assertLessEqual(width(size, text, 'hebrew'), room)

    def test_real_addon_reader_and_generated_firmware_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(FOLDER / 'en.json', folder / 'en.json')
            shutil.copyfile(DRAFT, folder / 'he.json')
            translations = i18n.Translations(folder)
            self.assertEqual(translations.resolve('he-IL'), 'he')
            self.assertEqual(translations.text('screen.settings.title', 'he'), 'הגדרות')
            for n, expected in [(0, 'לפני 0 שעות'), (1, 'לפני שעה'),
                                (2, 'לפני שעתיים'), (12, 'לפני 12 שעות')]:
                self.assertEqual(translations.text('screen.time.hours_ago', 'he', n=n), expected)
            self.assertEqual(translations.text('addon.errors.settings.invalid_value', 'he', setting='PWM'),
                             'ערך לא תקין עבור PWM.')
            self.assertEqual(translations.text('addon.errors.layout.tiles_max', 'he', n=2),
                             'יש לבחור שני אריחים לכל היותר.')
            self.assertEqual(translations.text('addon.errors.layout.tiles_max', 'he', n=4),
                             'יש לבחור 4 אריחים לכל היותר.')
            self.assertEqual(translations.text('addon.screen.builtin.page', 'he', page=3), 'מעבר לעמוד 3')
            self.assertEqual(translations.text('editor.nav.new_screen', 'he'), 'מסך חדש')
            self.assertEqual(translations.text('editor.page.label', 'he', page=4), 'עמוד 4')
            self.assertEqual(translations.text('editor.selection.title', 'he', n=2), 'שני אריחים')
            self.assertEqual(translations.text('editor.tile.goes_to.label', 'he'), 'מעבר לעמוד')
            self.assertEqual(translations.text('editor.installer.flow.step_of', 'he', step=2, steps=5),
                             'שלב 2 מתוך 5')
            self.assertEqual(translations.text('editor.tile.button.data_placeholder', 'he'),
                             '"brightness_pct": 30')
            self.assertEqual(translations.text('editor.events.wizard.summary.screens', 'he'), 'מסכים')
            self.assertEqual(translations.text('editor.plugins.state.on_screens', 'he', n=2), 'בשני מסכים')
            self.assertEqual(translations.text('editor.plugins.state.on_screens', 'he', n=4), 'ב-4 מסכים')
            self.assertEqual(translations.text('editor.doorbell.wizard.keep.minutes', 'he', n=10), '10 דק׳')
            self.assertEqual(translations.text('editor.auto.groups.lights', 'he'), 'תאורה')
            self.assertEqual(translations.text('editor.phone.page_tiles', 'he', n=2), 'שני אריחים')
            self.assertEqual(translations.text('editor.layoutbot.what.added', 'he', n=4), 'נוספו 4 אריחים')
            self.assertEqual(translations.text('editor.report.file_lines', 'he', n=2), 'שתי שורות')
            language, keys, texts, rule = GEN.table('he', folder)
            self.assertEqual((language, rule), ('he', 'hebrew'))
            self.assertEqual(dict(zip(keys, texts)), dict(GEN.screen_pairs(self.draft)))
            compiler = shutil.which('c++')
            if not compiler:
                self.skipTest('C++ compiler not installed')
            _, definitions = GEN.definitions('he', folder)
            source = folder / 'test.cpp'
            source.write_text('#include "components/smart_display/screen_text.h"\n'
                              '#include <cassert>\n#include <climits>\n' + definitions + r'''
int main() {
  using namespace screen_text;
  assert(std::string(LANGUAGE) == "he");
  assert(std::string(tr(txt::settings_title)) == "הגדרות");
  assert(plural(txt::time_hours_ago, 1) == "לפני שעה");
  assert(plural(txt::time_hours_ago, 2) == "לפני שעתיים");
  assert(plural(txt::time_hours_ago, 3) == "לפני 3 שעות");
  assert(plural_index(-2) == 1 && plural_index(-1) == 0 && plural_index(INT_MIN) == 2);
}
''', encoding='utf-8')
            exe = folder / 'test'
            subprocess.run([compiler, '-std=c++17', '-I', str(ROOT), str(source), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_integer_rules_match_cldr(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('Node is not installed')
        source = (ROOT / 'web' / 'src' / 'i18n.ts').read_text(encoding='utf-8')
        rule = re.search(r'^  hebrew: (.*),$', source, re.M).group(1)
        code = 'const rule = ' + rule + ';\n' + '''
const cldr = new Intl.PluralRules("he");
const forms = ["one", "two", "other"];
const values = Array.from({length: 161}, (_, i) => i - 30);
console.log(JSON.stringify(values.map(n => [n, rule(n), forms.indexOf(cldr.select(n))])));
'''
        for n, editor, cldr in json.loads(subprocess.check_output([node, '-e', code], text=True)):
            self.assertEqual(editor, cldr, n)
            self.assertEqual(i18n.PLURAL['hebrew'](n), cldr, n)


if __name__ == '__main__':
    unittest.main()
