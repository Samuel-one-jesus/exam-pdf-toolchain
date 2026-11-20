#!/usr/bin/env python3
"""Preflight known authoring hazards; does not edit author fragments."""
import argparse
import re
from tex_source import CheckError, commands, group, load_source, main_guard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    args = parser.parse_args()
    source = load_source(args.source)
    if '\u2717' in source.text:
        raise CheckError('SOURCE U+2717 has no glyph in Noto Serif CJK SC; use ×')
    for start, _, (value,) in commands(source, 'ce', 1):
        for arrow in re.finditer(r'<=>|->', value):
            cursor = arrow.end()
            for _ in range(2):
                if cursor >= len(value) or value[cursor] != '[':
                    break
                condition, cursor = group(value, cursor, '[', ']')
                # Balanced \text{...} arguments are valid places for Chinese.
                outside = []
                consumed = 0
                for begin, end, _ in commands(type(source)(condition, []), 'text', 1):
                    if begin >= consumed:
                        outside.append(condition[consumed:begin])
                        consumed = end
                outside.append(condition[consumed:])
                stripped = ''.join(outside)
                if re.search(r'[\u4e00-\u9fff]', stripped):
                    raise CheckError(f'SOURCE {source.location(start)}: Chinese arrow conditions require \\text{{...}}')
        if re.search(r'\]\s*_\s*(?:n|\{n\})', value):
            raise CheckError(f'SOURCE {source.location(start)}: polymer subscript must be outside \\ce')
    print('PASS source preflight')
    return 0


if __name__ == '__main__':
    raise SystemExit(main_guard(main))
