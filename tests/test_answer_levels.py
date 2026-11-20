"""Four independent answer fields and score-weighted syllabus profiles."""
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
from tex_source import main_guard

GOOD = (ROOT / 'tests/fixtures/answers_good.tex').read_text(encoding='utf-8')


class LevelTests(unittest.TestCase):
    def invoke(self, text=GOOD, *options):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fixture.tex'
            path.write_text(text, encoding='utf-8')
            output = io.StringIO()
            if not ({'--profile', '--level-targets'} & set(options)):
                options = ('--profile', 'chem_intro', *options)
            with patch.object(sys, 'argv', ['check_answers.py', str(path), *options]), contextlib.redirect_stdout(output):
                result = main_guard(check_answers.main)
            return result, output.getvalue()

    def test_four_parameter_records_and_weighted_percentages(self):
        status, output = self.invoke()
        self.assertEqual(status, 0, output)
        self.assertIn('ANSWER_DISTRIBUTION A=1 B=1 C=1 D=1', output)
        self.assertIn('LEVEL_DISTRIBUTION A: points=2/10; actual=20.00%', output)
        self.assertIn('LEVEL_DISTRIBUTION B: points=3/10; actual=30.00%', output)

    def test_level_and_difficulty_are_independent(self):
        text = GOOD.replace('{B}{B}{中档}', '{B}{B}{基础}').replace('{A}{A}{基础}', '{A}{A}{中档}')
        status, output = self.invoke(text)
        self.assertEqual(status, 0, output)

    def test_same_question_counts_but_wrong_weights_fail(self):
        text = (ROOT / 'tests/fixtures/answers_weighted_bad.tex').read_text(encoding='utf-8')
        status, output = self.invoke(text)
        self.assertEqual(status, 1, output)
        self.assertIn('ANSWER_DISTRIBUTION A=1 B=1 C=1 D=1', output)
        self.assertIn('LEVEL_DISTRIBUTION A: points=4/10; actual=40.00%', output)
        self.assertIn('FAIL LEVEL_DISTRIBUTION', output)
        self.assertEqual(self.invoke(text, '--level-tolerance', '20')[0], 0)

    def test_separate_subject_profiles_and_explicit_targets(self):
        self.assertEqual(self.invoke(GOOD, '--profile', 'general_chemistry', '--level-tolerance', '0')[0], 1)
        self.assertEqual(self.invoke(GOOD, '--level-targets', 'A=20,B=30,C=30,D=20', '--level-tolerance', '0')[0], 0)

    def test_missing_scores_or_inconsistent_total_fail(self):
        for text in (GOOD.replace(r'\ExamTotal{10}', ''),
                     GOOD.replace(r'\ExamTotal{10}', r'\ExamTotal{11}'),
                     GOOD.replace(r'\QuestionPoints{T1}{I}{2}', ''),
                     GOOD + r'\QuestionPoints{T5}{I}{1}'):
            with self.subTest(text=text):
                self.assertEqual(self.invoke(text)[0], 1)

    def test_subquestions_inherit_parent_without_double_counting(self):
        text = GOOD + r'\SubquestionPoints{T1.a}{T1}{0.5}\SubquestionPoints{T1.b}{T1}{1.5}'
        status, output = self.invoke(text)
        self.assertEqual(status, 0, output)
        self.assertIn('A: points=2/10', output)

    def test_leaf_records_have_individual_levels(self):
        text = GOOD.replace(r'\AnswerKeyEntry{T1}{A}{A}{基础}',
                            r'\AnswerKeyEntry{T1.a}{A}{A}{基础}\AnswerKeyEntry{T1.b}{B}{B}{中档}')
        text = text.replace(r'\AnswerDetail{T1}{A}{A}{基础}',
                            r'\AnswerDetail{T1.a}{A}{A}{基础}\AnswerDetail{T1.b}{B}{B}{中档}')
        text += r'\SubquestionPoints{T1.a}{T1}{1}\SubquestionPoints{T1.b}{T1}{1}'
        status, output = self.invoke(text, '--level-targets', 'A=10,B=40,C=30,D=20', '--level-tolerance', '0')
        self.assertEqual(status, 0, output)

    def test_partial_and_overlapping_hierarchies_fail(self):
        for extra in (
            r'\SubquestionPoints{T1.a}{missing}{2}',
            r'\SubquestionPoints{T1}{T1}{2}',
            r'\SubquestionPoints{T1.a}{T1}{1}',
        ):
            with self.subTest(extra=extra):
                self.assertEqual(self.invoke(GOOD + extra)[0], 1)
        text = GOOD + r'\SubquestionPoints{T1.a}{T1}{2}'
        text = text.replace(r'\end{answerkey}', r'\AnswerKeyEntry{T1.a}{A}{A}{基础}\end{answerkey}')
        text = text.replace(r'\end{detailedanswers}', r'\AnswerDetail{T1.a}{A}{A}{基础}\end{detailedanswers}')
        status, output = self.invoke(text)
        self.assertEqual(status, 1, output)
        self.assertIn('double counting', output)

    def test_domains_and_cross_checks(self):
        cases = [('{A}{A}{基础}', '{A}{A}{1}', 'DIFFICULTY'),
                 ('{A}{A}{基础}', '{A}{E}{基础}', 'EXAM_LEVEL'),
                 ('{A}{A}{基础}', '{AC}{A}{基础}', 'ANSWER')]
        for old, new, marker in cases:
            with self.subTest(marker=marker):
                status, output = self.invoke(GOOD.replace(old, new))
                self.assertEqual(status, 1, output)
                self.assertIn(marker, output)
        for field, value, marker in ((1, 'B', 'ANSWER'), (2, 'B', 'EXAM_LEVEL'), (3, '较难', 'DIFFICULTY')):
            values = ['T1', 'A', 'A', '基础']
            values[field] = value
            changed = r'\AnswerDetail' + ''.join('{' + item + '}' for item in values)
            status, output = self.invoke(GOOD.replace(r'\AnswerDetail{T1}{A}{A}{基础}', changed))
            self.assertEqual(status, 1, output)
            self.assertIn('FAIL ' + marker, output)

    def test_bad_configs_fail(self):
        options = [('--profile', 'unknown'), ('--profiles', '/missing.json'),
                   ('--level-targets', 'A=10,B=10,C=10,D=10'),
                   ('--level-targets', 'A=20,A=30,C=30,D=20'),
                   ('--level-targets', 'A=20,B=30,C=30'),
                   ('--level-targets', 'invalid'), ('--level-tolerance', 'NaN'),
                   ('--level-tolerance', '-1'), ('--level-tolerance', '101'),
                   ('--level-tolerance', 'abc')]
        for option in options:
            with self.subTest(option=option):
                status, output = self.invoke(GOOD, *option)
                self.assertEqual(status, 1, output)
                self.assertIn('CONFIG', output)


if __name__ == '__main__':
    unittest.main()
