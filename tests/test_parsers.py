"""Boundary tests for literal parsing and metadata validation."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check_answers
import check_equations
import check_points
import check_source
from tex_source import CheckError, Source, commands, group, load_source, main_guard, uncomment


class EquationTests(unittest.TestCase):
    def test_balanced_variations(self):
        equations = [
            'H2(s) -> H2(l)', 'H2 -> H2(g)', 'H2 -> H2 ^',
            'AgCl -> AgCl v', 'H2 -> H2↑', 'AgCl -> AgCl↓',
            'Lv -> Lv', 'Fe_{2}O_{3} -> Fe2O3', '0.5O2 -> 1/2O2',
            'Ca(NO3)2 -> Ca^2+ + 2NO3-',
            'K4[Fe(CN)6] -> 4K+ + [Fe(CN)6]^4-',
            r'H2 ->[\text{高温 [测试]}][\text{条件}] H2',
            'CuSO4·5H2O -> CuSO4 + 5H2O',
            r'CuSO4\cdot5H2O -> CuSO4 + 5H2O',
            'Fe^{3+} + e- -> Fe^{2+}', 'OH^- + H^+ -> H2O',
            'Cr2O7^2- + 14H+ + 6e- -> 2Cr^3+ + 7H2O',
            'Zn-2e- -> Zn^2+',
            'H2O -> [H2O]', '[Ag(NH3)2]OH -> AgOH + 2NH3',
        ]
        for equation in equations:
            with self.subTest(equation=equation):
                self.assertEqual(check_equations.check_equation(equation), [])

    def test_invalid_equations_fail_closed(self):
        equations = [
            'H2 ->', '-> H2', 'H2 -> H2 -> H2', 'H2',
            'H2 + -> H2', 'H2 -> H2 +', '0H2 -> H2',
            '1/0H2 -> H2', 'H0 -> H', 'H() -> H',
            '(H2 -> H2', '[H2) -> H2', 'H2] -> H2',
            'Xx -> H2', 'RCH3 -> CH4', 'H2_xyz -> H2',
            'mH2 -> H2', 'e^- -> e-', 'H2 ->[unfinished H2',
        ]
        for equation in equations:
            with self.subTest(equation=equation), self.assertRaises(CheckError):
                check_equations.check_equation(equation)

    def test_charge_and_subscript_distinct(self):
        atoms, charge = check_equations.species('MnO4-')
        self.assertEqual(atoms['O'], 4)
        self.assertEqual(charge, -1)
        atoms, charge = check_equations.species('Cr2O7^2-')
        self.assertEqual(atoms['O'], 7)
        self.assertEqual(charge, -2)


class SourceTests(unittest.TestCase):
    def test_comments(self):
        text = '% ignored\n' + r'\% literal % removed' + '\n' + r'\\% removed' + '\n'
        self.assertEqual(uncomment(text), '\n' + r'\% literal ' + '\n' + r'\\' + '\n')

    def test_balanced_arguments(self):
        source = Source(r'\Macro{T1}{\ce{H2O}}{3}', [])
        self.assertEqual(list(commands(source, 'Macro', 3))[0][2], ['T1', r'\ce{H2O}', '3'])
        self.assertEqual(source.location(0), '<input>')
        self.assertEqual(group(r'{a\{b\}c}', 0)[0], r'a\{b\}c')

    def test_bad_groups(self):
        for text in ('missing', '{unfinished'):
            with self.subTest(text=text), self.assertRaises(CheckError):
                group(text, 0)
        with self.assertRaises(CheckError):
            list(commands(Source(r'\Macro{a}', []), 'Macro', 2))

    def test_reader_rejects_programs_and_dynamic_input(self):
        contents = [r'\newcommand{\x}{data}', r'\iftrue text\fi',
                    r'\begin{verbatim}data\end{verbatim}', r'\input{\dynamic}',
                    r'\input unbraced', r'\input{not-present}']
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fixture.tex'
            for content in contents:
                path.write_text(content, encoding='utf-8')
                with self.subTest(content=content), self.assertRaises(CheckError):
                    load_source(path)

    def test_line_location_and_include_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'main.tex').write_text('first\n' + r'\include{part.tex}' + '\nlast', encoding='utf-8')
            (root / 'part.tex').write_text('part\n' + r'\ce{H2 -> H3}', encoding='utf-8')
            source = load_source(root / 'main.tex')
            self.assertIn('part.tex:2', source.location(source.text.index(r'\ce')))
            self.assertIn('main.tex:3', source.location(source.text.index('last')))

    def test_guard(self):
        def bad():
            raise CheckError('expected failure')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main_guard(bad), 1)
        self.assertIn('expected failure', output.getvalue())


class MetadataTests(unittest.TestCase):
    def invoke(self, module, text, *options):
        if module is check_answers:
            options = ('--profile', 'chem_intro', *options)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fixture.tex'
            path.write_text(text, encoding='utf-8')
            output = io.StringIO()
            with patch.object(sys, 'argv', [module.__file__, str(path), *options]), contextlib.redirect_stdout(output):
                result = main_guard(module.main)
            return result, output.getvalue()

    def test_bad_answer_structures(self):
        good = (ROOT / 'tests/fixtures/answers_good.tex').read_text(encoding='utf-8')
        cases = [
            (good.replace(r'\end{answerkey}', ''), 'STRUCTURE'),
            (good.replace(r'\begin{answerkey}', r'\begin{answerkey}\begin{answerkey}'), 'STRUCTURE'),
            (good + r'\AnswerKeyEntry{outside}{A}{A}{基础}', 'STRUCTURE'),
            (good.replace('{T1}', '{bad id}'), 'ID'),
            (good.replace('{A}', '{}'), 'ANSWER'),
            (good.replace('{A}{A}{基础}', '{A}{A}{6}'), 'DIFFICULTY'),
            (r'\begin{answerkey}\end{answerkey}', 'EMPTY'),
            (good + r'\QuestionPoints{T5}{I}{1}', 'SCORES'),
        ]
        for content, marker in cases:
            with self.subTest(marker=marker):
                status, output = self.invoke(check_answers, content)
                self.assertEqual(status, 1, output)
                self.assertIn(marker, output)

    def test_nested_braces_parse_but_answer_domain_is_enforced(self):
        text = (r'\begin{answerkey}\AnswerKeyEntry{T1}{\ce{H2O}}{A}{基础}\end{answerkey}'
                r'\begin{detailedanswers}\AnswerDetail{T1}{\ce{H2O}}{A}{基础}\end{detailedanswers}')
        status, output = self.invoke(check_answers, text)
        self.assertEqual(status, 1, output)
        self.assertIn('ANSWER', output)

    def test_distribution_policy(self):
        text = (ROOT / 'tests/fixtures/answers_distribution_bad.tex').read_text(encoding='utf-8')
        self.assertEqual(self.invoke(check_answers, text, '--max-spread', '4')[0], 0)
        self.assertEqual(self.invoke(check_answers, text, '--max-spread', '-1')[0], 1)

    def test_points_errors(self):
        good = (ROOT / 'tests/fixtures/points_good.tex').read_text(encoding='utf-8')
        cases = [
            (good + r'\ExamTotal{10}', 'TOTAL'),
            (good.replace('{T1}{I}{4}', '{bad id}{I}{4}'), 'ID'),
            (good.replace('{T1}{I}{4}', '{T1}{I}{-4}'), 'POINTS'),
            (good.replace('{T1}{I}{4}', '{T1}{I}{four}'), 'POINTS'),
            (good.replace('{T1}{I}{4}', '{T1}{MISSING}{4}'), 'PARENT'),
            (good.replace('{T1.a}{T1}{4}', '{T1.a}{missing}{4}'), 'PARENT'),
            (good.replace('{T1.a}{T1}{4}', '{T1.a}{T1}{3}'), 'SUBQUESTIONS'),
            (good.replace('{T1.a}{T1}{4}', '{T1}{T1}{4}'), 'DUPLICATE'),
            (good + r'\StepPoints{T1}{s1}{4}', 'STEPS'),
            (good + r'\StepPoints{unknown}{s1}{4}', 'PARENT'),
            (good + r'\StepPoints{T1.a}{bad id}{4}', 'ID'),
            (r'\ExamTotal{10}', 'EMPTY'),
        ]
        for content, marker in cases:
            with self.subTest(marker=marker):
                status, output = self.invoke(check_points, content)
                self.assertEqual(status, 1, output)
                self.assertIn(marker, output)

    def test_source_preflight(self):
        cases = [
            ('\u2717', 1),
            (r'\ce{H2 ->[高温] H2}', 1),
            (r'\ce{H2 ->[\text{高温}] H2}', 0),
            (r'\ce{H2 ->[\text{高温}][裸中文] H2}', 1),
            (r'\ce{H2 ->[\text{\text{高}} 裸中文] H2}', 1),
            (r'\ce{[-CH2-CH2-]_n}', 1),
            (r'$\ce{[-CH2-CH2-]}_n$', 0),
            (r'\ce{[Ag(NH3)2]OH}', 0),
        ]
        for content, expected in cases:
            with self.subTest(content=content):
                status, output = self.invoke(check_source, content)
                self.assertEqual(status, expected, output)


if __name__ == '__main__':
    unittest.main()
