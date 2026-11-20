"""Executable fixtures: values below are parser test data, not exam content."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'fixtures'
os.environ['PYTHONUTF8'] = '1'


class CommandTests(unittest.TestCase):
    def run_check(self, script, filename, expected, message, *options):
        if script == 'check_answers.py' and not ({'--profile', '--level-targets'} & set(options)):
            options = ('--profile', 'chem_intro', *options)
        result = subprocess.run(
            [sys.executable, str(ROOT / script), str(FIXTURES / filename), *options],
            capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertIn(message, result.stdout + result.stderr)

    def test_equation_positive(self):
        self.run_check('check_equations.py', 'equations_good.tex', 0, 'PASS')

    def test_atom_failure(self):
        self.run_check('check_equations.py', 'equations_atoms_bad.tex', 1, 'ATOMS')

    def test_charge_failure(self):
        self.run_check('check_equations.py', 'equations_charge_bad.tex', 1, 'CHARGE')

    def test_complex_not_erased(self):
        self.run_check('check_equations.py', 'equations_complex_bad.tex', 1, 'ATOMS')

    def test_unsupported_formula_fails(self):
        self.run_check('check_equations.py', 'equations_unknown_bad.tex', 1, 'PARSE')

    def test_empty_equations_fail(self):
        self.run_check('check_equations.py', 'empty.tex', 1, 'EMPTY')

    def test_empty_equations_explicit_optout(self):
        self.run_check('check_equations.py', 'empty.tex', 0, 'SKIP', '--allow-empty')

    def test_answer_positive(self):
        self.run_check('check_answers.py', 'answers_good.tex', 0, 'PASS')

    def test_answer_failure(self):
        self.run_check('check_answers.py', 'answers_mismatch_bad.tex', 1, 'ANSWER')

    def test_difficulty_failure(self):
        self.run_check('check_answers.py', 'answers_difficulty_bad.tex', 1, 'DIFFICULTY')

    def test_exam_level_failure(self):
        self.run_check('check_answers.py', 'answers_level_bad.tex', 1, 'EXAM_LEVEL')

    def test_weighted_exam_level_failure(self):
        self.run_check('check_answers.py', 'answers_weighted_bad.tex', 1, 'LEVEL_DISTRIBUTION')

    def test_numeric_difficulty_failure(self):
        self.run_check('check_answers.py', 'answers_numeric_difficulty_bad.tex', 1, 'DIFFICULTY')

    def test_symbolic_equation_positive(self):
        self.run_check('check_equations.py', 'equations_symbolic_good.tex', 0, 'PASS 3 equation(s)')

    def test_symbolic_equation_failure(self):
        self.run_check('check_equations.py', 'equations_symbolic_bad.tex', 1, 'ATOMS')

    def test_explicit_equation_exemption(self):
        self.run_check('check_equations.py', 'equations_skip_good.tex', 0, 'SKIPPED 1 equation(s) by directive')

    def test_missing_exemption_reason(self):
        self.run_check('check_equations.py', 'equations_skip_missing_reason_bad.tex', 1, 'DIRECTIVE')

    def test_empty_exemption_reason(self):
        self.run_check('check_equations.py', 'equations_skip_empty_reason_bad.tex', 1, 'DIRECTIVE')

    def test_distribution_failure(self):
        self.run_check('check_answers.py', 'answers_distribution_bad.tex', 1, 'DISTRIBUTION')

    def test_missing_answer(self):
        self.run_check('check_answers.py', 'answers_missing_bad.tex', 1, 'MISSING')

    def test_duplicate_answer(self):
        self.run_check('check_answers.py', 'answers_duplicate_bad.tex', 1, 'DUPLICATE')

    def test_points_positive(self):
        self.run_check('check_points.py', 'points_good.tex', 0, 'PASS')

    def test_total_failure(self):
        self.run_check('check_points.py', 'points_total_bad.tex', 1, 'TOTAL')

    def test_steps_failure(self):
        self.run_check('check_points.py', 'points_steps_bad.tex', 1, 'STEPS')

    def test_question_failure(self):
        self.run_check('check_points.py', 'points_question_bad.tex', 1, 'QUESTIONS')

    def test_missing_steps(self):
        self.run_check('check_points.py', 'points_missing_bad.tex', 1, 'STEPS')

    def test_points_duplicate(self):
        self.run_check('check_points.py', 'points_duplicate_bad.tex', 1, 'DUPLICATE')

    def test_empty_answers(self):
        self.run_check('check_answers.py', 'empty.tex', 1, 'EMPTY')

    def test_empty_points(self):
        self.run_check('check_points.py', 'empty.tex', 1, 'EMPTY')

    def test_missing_file(self):
        for script in ('check_equations.py', 'check_answers.py', 'check_points.py'):
            with self.subTest(script=script):
                self.run_check(script, 'nonexistent.tex', 1, 'INPUT')

    def test_nested_input_and_comments(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'parts').mkdir()
            (root / 'main.tex').write_text(
                r'\documentclass{article}' + '\n' + r'\input{absent-preamble}' + '\n'
                + r'\begin{document}\input{parts/a}\end{document}', encoding='utf-8')
            (root / 'parts' / 'a.tex').write_text(
                '% ' + r'\ce{H2 -> H3}' + '\n' + r'\ce{H2 -> H2}\input{parts/b}', encoding='utf-8')
            (root / 'parts' / 'b.tex').write_text(r'\ce{O2 -> O2}', encoding='utf-8')
            result = subprocess.run([sys.executable, str(ROOT / 'check_equations.py'),
                                     str(root / 'main.tex')], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('2 equation', result.stdout)

    def test_input_cycle_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'cycle.tex'
            path.write_text(r'\input{cycle}', encoding='utf-8')
            result = subprocess.run([sys.executable, str(ROOT / 'check_equations.py'), str(path)],
                                    capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 1)
            self.assertIn('cycle', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
