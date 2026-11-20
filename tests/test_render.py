import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import render_pages
from tex_source import main_guard


class RenderTests(unittest.TestCase):
    def invoke(self, pages, info_status=0, info_text='Pages: 3\n', render_status=0, create_png=True):
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            def fake_run(command, **kwargs):
                calls.append(command)
                if command[0] == 'pdfinfo':
                    return subprocess.CompletedProcess(command, info_status, stdout=info_text)
                if create_png and render_status == 0:
                    Path(command[-1]).with_suffix('.png').touch()
                return subprocess.CompletedProcess(command, render_status)
            output = io.StringIO()
            argv = ['render_pages.py', '/fixture.pdf', pages, directory]
            with patch.object(sys, 'argv', argv), patch.object(render_pages.subprocess, 'run', fake_run), contextlib.redirect_stdout(output):
                status = main_guard(render_pages.main)
            return status, output.getvalue(), calls

    def test_valid_ranges_sorted_and_deduplicated(self):
        status, output, calls = self.invoke('3,1-2,2')
        self.assertEqual(status, 0, output)
        self.assertEqual([cmd[2] for cmd in calls[1:]], ['1', '2', '3'])

    def test_invalid_syntax_and_bounds(self):
        for pages in ('0', '1,,2', '1;echo', '2-1', '4', '1-999999999'):
            with self.subTest(pages=pages):
                self.assertEqual(self.invoke(pages)[0], 1)

    def test_pdfinfo_failure(self):
        self.assertEqual(self.invoke('1', info_status=1)[0], 1)
        self.assertEqual(self.invoke('1', info_text='not a pdf')[0], 1)

    def test_poppler_failure_or_missing_file(self):
        self.assertEqual(self.invoke('1', render_status=1)[0], 1)
        self.assertEqual(self.invoke('1', create_png=False)[0], 1)


if __name__ == '__main__':
    unittest.main()
