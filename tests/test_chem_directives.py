"""Symbolic equations and explicit, single-reaction exemptions."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check_equations
from tex_source import main_guard


class ChemDirectiveTests(unittest.TestCase):
    def invoke(self, text=None, fixture=None, files=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'main.tex'
            if fixture:
                text = (ROOT / 'tests/fixtures' / fixture).read_text(encoding='utf-8')
            path.write_text(text, encoding='utf-8')
            for name, content in (files or {}).items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding='utf-8')
            output = io.StringIO()
            with patch.object(sys, 'argv', ['check_equations.py', str(path)]), contextlib.redirect_stdout(output):
                status = main_guard(check_equations.main)
            return status, output.getvalue()

    def test_symbolic_good_fixture(self):
        status, output = self.invoke(fixture='equations_symbolic_good.tex')
        self.assertEqual(status, 0, output)
        self.assertIn('PASS 3 equation(s)', output)
        self.assertIn('SKIPPED 0 equation(s) by directive', output)

    def test_symbolic_bad_fixture(self):
        status, output = self.invoke(fixture='equations_symbolic_bad.tex')
        self.assertEqual(status, 1, output)
        self.assertIn('ATOMS', output)
        self.assertIn('n', output)
        self.assertNotIn('PARSE', output)

    def test_symbolic_charge_not_ignored(self):
        status, output = self.invoke(r'\ce{nFe^3+ -> nFe^2+}')
        self.assertEqual(status, 1, output)
        self.assertIn('CHARGE', output)

    def test_skip_with_reason_is_counted(self):
        status, output = self.invoke(fixture='equations_skip_good.tex')
        self.assertEqual(status, 0, output)
        self.assertIn('PASS 1 equation(s)', output)
        self.assertIn('SKIPPED 1 equation(s) by directive', output)
        self.assertIn('reason=待配平题干夹具，故意保留骨架式', output)
        self.assertIn('main.tex:2', output)

    def test_skip_all_equations_individually_is_valid(self):
        text = '% chemcheck: skip reason=骨架式夹具\n' + r'\ce{H2 + O2 -> H2O}'
        status, output = self.invoke(text)
        self.assertEqual(status, 0, output)
        self.assertIn('PASS 0 equation(s)', output)
        self.assertIn('SKIPPED 1 equation(s) by directive', output)

    def test_invalid_reason_fixtures_fail(self):
        for fixture in ('equations_skip_missing_reason_bad.tex', 'equations_skip_empty_reason_bad.tex'):
            with self.subTest(fixture=fixture):
                status, output = self.invoke(fixture=fixture)
                self.assertEqual(status, 1, output)
                self.assertIn('DIRECTIVE', output)
                self.assertIn('reason', output)

    def test_directive_applies_only_to_next_equation(self):
        text = ('% chemcheck: skip reason=第一式是骨架式\n'
                + r'\ce{H2 + O2 -> H2O}' + '\n' + r'\ce{Fe^3+ -> Fe^2+}')
        status, output = self.invoke(text)
        self.assertEqual(status, 1, output)
        self.assertIn('SKIPPED 1 equation(s) by directive', output)
        self.assertIn('CHARGE', output)

    def test_orphan_ambiguous_and_inline_directives_fail(self):
        for suffix in ('\n' + r'\ce{H2 -> H2}', 'text\n' + r'\ce{H2 -> H2}',
                       r'\ce{H2O}', r'\ce{H2 -> H2} \ce{O2 -> O2}', ''):
            with self.subTest(suffix=suffix):
                status, output = self.invoke('% chemcheck: skip reason=fixture\n' + suffix)
                self.assertEqual(status, 1, output)
                self.assertIn('DIRECTIVE', output)
        status, output = self.invoke('text % chemcheck: skip reason=inline\n' + r'\ce{H2 -> H2}')
        self.assertEqual(status, 1, output)
        self.assertIn('DIRECTIVE', output)

    def test_directives_do_not_leak_across_includes(self):
        status, output = self.invoke(r'\input{a}\input{b}', files={
            'a.tex': '% chemcheck: skip reason=不能跨文件\n',
            'b.tex': r'\ce{H2 + O2 -> H2O}',
        })
        self.assertEqual(status, 1, output)
        self.assertIn('DIRECTIVE', output)
        self.assertIn('ATOMS', output)

    def test_included_directive_preserves_line_and_reason(self):
        status, output = self.invoke(r'\input{parts/a}', files={
            'parts/a.tex': '\n% chemcheck: skip reason=片段骨架式\n' + r'\ce{H2 + O2 -> H2O}',
        })
        self.assertEqual(status, 0, output)
        self.assertIn('a.tex:3', output)
        self.assertIn('reason=片段骨架式', output)

    def test_reason_is_data_not_executable_tex(self):
        text = '% chemcheck: skip reason=参考 \\ce{invalid -> invalid}\n' + r'\ce{H2 + O2 -> H2O}'
        status, output = self.invoke(text)
        self.assertEqual(status, 0, output)
        self.assertIn('SKIPPED 1 equation(s)', output)


if __name__ == '__main__':
    unittest.main()
