#!/usr/bin/env python3
"""Validate page selection and render with Poppler, without shell evaluation."""
import argparse
from pathlib import Path
import re
import subprocess
from tex_source import CheckError, main_guard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf')
    parser.add_argument('pages')
    parser.add_argument('output')
    args = parser.parse_args()
    result = subprocess.run(['pdfinfo', args.pdf], capture_output=True, text=True, check=False)
    match = re.search(r'^Pages:\s*(\d+)', result.stdout, re.M)
    if result.returncode or not match:
        raise CheckError('RENDER could not read PDF page count')
    page_count = int(match[1])
    if not re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?(?:,[1-9]\d*(?:-[1-9]\d*)?)*', args.pages):
        raise CheckError('RENDER pages must look like 1,3-5')
    pages = set()
    for item in args.pages.split(','):
        bounds = [int(value) for value in item.split('-')]
        first, last = bounds[0], bounds[-1]
        if first > last or last > page_count:
            raise CheckError(f'RENDER invalid range {item}; document has {page_count} pages')
        pages.update(range(first, last + 1))
    directory = Path(args.output)
    directory.mkdir(parents=True, exist_ok=True)
    for page in sorted(pages):
        prefix = directory / f'page-{page:03d}'
        completed = subprocess.run(['pdftoppm', '-f', str(page), '-l', str(page),
                                    '-singlefile', '-r', '110', '-png', args.pdf, str(prefix)], check=False)
        if completed.returncode or not prefix.with_suffix('.png').is_file():
            raise CheckError(f'RENDER failed on page {page}')
    print(f'PASS rendered pages {sorted(pages)} to {directory}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main_guard(main))
