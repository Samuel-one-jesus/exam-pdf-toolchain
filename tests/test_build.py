"""Linux end-to-end build gates, including deliberately broken TeX sources."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildTests(unittest.TestCase):
    def run_build(self, payload, pages='1'):
        with tempfile.TemporaryDirectory(prefix='exam build ') as directory:
            root = Path(directory)
            tex = (r'\input{preamble.tex}' + '\n'
                   + r'\input{examstyle.tex}\input{checkmeta.tex}' + '\n'
                   + r'\begin{document}' + '\n'
                   + r'\ce{H2 -> H2}' + '\n'
                   + (ROOT / 'tests/fixtures/points_good.tex').read_text(encoding='utf-8')
                   + (ROOT / 'tests/fixtures/answers_good.tex').read_text(encoding='utf-8')
                   + payload + '\n' + r'\end{document}' + '\n')
            # points_good has two question IDs; avoid cross-ID disagreement by
            # using four 1-point scoring records consistent with answers_good.
            begin = tex.index(r'\ExamTotal')
            end = tex.index(r'\begin{answerkey}')
            scores = r'\ExamTotal{4}\MajorQuestion{I}{测试记录}{4}'
            for number in range(1, 5):
                scores += f'\\QuestionPoints{{T{number}}}{{I}}{{1}}\\StepPoints{{T{number}}}{{s1}}{{1}}'
            tex = tex[:begin] + scores + '\n' + tex[end:]
            entry = root / 'fixture.tex'
            entry.write_text(tex, encoding='utf-8')
            completed = subprocess.run(['bash', str(ROOT / 'build.sh'), str(entry), pages,
                                        str(root / 'output space'), 'chem_intro'], capture_output=True,
                                       text=True, encoding='utf-8')
            pdf = root / 'output space/fixture.pdf'
            if completed.returncode == 0 and pdf.is_file():
                extracted = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True,
                                           text=True, encoding='utf-8', check=True)
                completed.stdout += '\nPDF_TEXT:\n' + extracted.stdout
            logs = '\n'.join(path.read_text(encoding='utf-8', errors='replace')
                             for path in (root / 'output space').glob('*.pass*.log'))
            pngs = list((root / 'output space/png').glob('*.png'))
            return completed, logs, len(pngs)

    def test_clean_build(self):
        result, _, images = self.run_build('模板夹具 English 123。')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('^! =0; Missing character=0; Overfull', result.stdout)
        self.assertEqual(images, 1)
        compact = re.sub(r'\s+', '', result.stdout.split('PDF_TEXT:')[-1])
        self.assertIn('第T1题答案：A（考试水平A；难度基础）', compact)

    def test_explicit_exemption_is_visible_in_build(self):
        payload = '\n% chemcheck: skip reason=构建骨架式夹具\n' + r'\ce{H2 + O2 -> H2O}'
        result, _, images = self.run_build(payload)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('BUILD CHEMCHECK: SKIPPED 1 equation(s) by directive', result.stdout)
        self.assertIn('reason=构建骨架式夹具', result.stdout)
        self.assertEqual(images, 1)

    def test_symbolic_equation_builds(self):
        result, _, images = self.run_build(r'\ce{nCO + 2nH2 -> (CH2)$_n$ + nH2O}')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('SKIPPED 0 equation(s)', result.stdout)
        self.assertEqual(images, 1)

    def test_grid_groups_and_box_body(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'grid'
            result = subprocess.run(['bash', str(ROOT / 'build.sh'), str(ROOT / 'examples/grid-smoke.tex'),
                                     '1', str(output), 'chem_intro'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            log = (output / 'grid-smoke.pass2.log').read_text(encoding='utf-8')
            self.assertRegex(log, r'CHECKMETA GRID first=1;\s*count=9')
            self.assertRegex(log, r'CHECKMETA GRID first=10;\s*count=8')
            text = subprocess.run(['pdftotext', '-layout', str(output / 'grid-smoke.pdf'), '-'],
                                   capture_output=True, text=True, encoding='utf-8', check=True).stdout
            compact = re.sub(r'\s+', '', text)
            self.assertIn('第1题答案：A（考试水平A；难度基础）', compact)
            self.assertIn('第17题', compact)
            self.assertIn('跨页盒子测试行40', compact)

    def test_tex_error_gate(self):
        result, logs, images = self.run_build(r'\DeliberatelyUndefinedCommand')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('! Undefined control sequence', logs)
        self.assertEqual(images, 0)

    def test_missing_glyph_gate(self):
        result, logs, images = self.run_build(r'\char"10FFFF')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing character', logs)
        self.assertEqual(images, 0)

    def test_overfull_gate(self):
        result, logs, images = self.run_build(r'\noindent\hbox to 1pt{DeliberatelyWideText}')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(r'Overfull \hbox', logs)
        self.assertEqual(images, 0)

    def test_render_out_of_bounds(self):
        result, _, images = self.run_build('占位', pages='999')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('RENDER invalid range', result.stdout)
        self.assertEqual(images, 0)


if __name__ == '__main__':
    unittest.main()
