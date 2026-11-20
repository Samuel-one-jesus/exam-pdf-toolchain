"""Literal TeX fragment reader shared by validators; never executes TeX."""
from dataclasses import dataclass, field
from pathlib import Path
import re


class CheckError(ValueError):
    pass


@dataclass
class Source:
    text: str
    spans: list
    comments: list = field(default_factory=list)

    def origin(self, offset):
        for start, end, path, line, chunk in self.spans:
            if start <= offset < end:
                return path, line + chunk[:offset-start].count('\n')
        return None

    def location(self, offset):
        origin = self.origin(offset)
        return f'{origin[0]}:{origin[1]}' if origin else '<input>'


@dataclass(frozen=True)
class Comment:
    path: Path
    line: int
    text: str
    standalone: bool


def comment_index(line):
    for index, char in enumerate(line):
        if char != '%':
            continue
        backslashes = 0
        cursor = index - 1
        while cursor >= 0 and line[cursor] == '\\':
            backslashes += 1
            cursor -= 1
        if backslashes % 2 == 0:
            return index
    return None


def uncomment(text):
    """Keep line numbers, respecting escaped percent signs and double slashes."""
    result = []
    for line in text.splitlines(keepends=True):
        index = comment_index(line)
        if index is not None:
            line = line[:index] + ('\n' if line.endswith('\n') else '')
        result.append(line)
    return ''.join(result)


def group(text, start, opening='{', closing='}'):
    if start >= len(text) or text[start] != opening:
        raise CheckError(f'PARSE expected {opening!r} near {text[start:start+50]!r}')
    depth = 1
    index = start + 1
    brace_depth = 0
    while index < len(text):
        char = text[index]
        if char == '\\':
            # Skip control symbols only; braces in \text{...} still count.
            if index + 1 < len(text) and not text[index + 1].isalpha():
                index += 2
                continue
        if opening == '[':
            if char == '{':
                brace_depth += 1
            elif char == '}':
                brace_depth -= 1
        if not brace_depth:
            if char == opening:
                depth += 1
            elif char == closing:
                depth -= 1
                if depth == 0:
                    return text[start + 1:index], index + 1
        index += 1
    raise CheckError(f'PARSE unclosed {opening!r} at offset {start}')


def commands(source, name, arity):
    pattern = re.compile(r'(?<!\\)\\' + re.escape(name) + r'(?![A-Za-z])')
    for match in pattern.finditer(source.text):
        cursor = match.end()
        args = []
        try:
            for _ in range(arity):
                while cursor < len(source.text) and source.text[cursor].isspace():
                    cursor += 1
                arg, cursor = group(source.text, cursor)
                args.append(arg.strip())
        except CheckError as error:
            raise CheckError(f'{source.location(match.start())}: {error}') from error
        yield match.start(), cursor, args


def load_source(filename):
    entry = Path(filename).resolve()
    base = entry.parent
    chunks = []
    spans = []
    comments = {}
    length = 0

    def append(text, path, line):
        nonlocal length
        if text:
            spans.append((length, length + len(text), path, line, text))
            chunks.append(text)
            length += len(text)

    def visit(path, stack, is_entry=False):
        path = path.resolve()
        if path in stack:
            raise CheckError(f'INPUT include cycle: {path}')
        if len(stack) >= 64:
            raise CheckError('INPUT include nesting exceeds 64')
        try:
            raw = path.read_text(encoding='utf-8-sig')
            text = uncomment(raw)
        except (OSError, UnicodeError) as error:
            raise CheckError(f'INPUT {path}: {error}') from error
        line = 1
        if is_entry:
            begin = re.search(r'\\begin\s*\{document\}', text)
            if begin:
                line += text[:begin.end()].count('\n')
                text = text[begin.end():]
                end = re.search(r'\\end\s*\{document\}', text)
                if end:
                    text = text[:end.start()]
        for number, raw_line in enumerate(raw.splitlines(), 1):
            if not line <= number <= line + text.count('\n'):
                continue
            index = comment_index(raw_line)
            if index is not None:
                comments[path, number] = Comment(path, number, raw_line[index+1:].strip(),
                                                 not raw_line[:index].strip())
        # Validators intentionally accept literal author data, not arbitrary TeX programs.
        if re.search(r'\\(?:newcommand|renewcommand|def|gdef|edef|if[a-zA-Z]*|else|fi|verb)(?![A-Za-z])|\\begin\s*\{(?:verbatim|comment)\}', text):
            raise CheckError(f'INPUT {path}: macro definitions, conditionals and verbatim are unsupported in checked content')
        cursor = 0
        for match in re.finditer(r'\\(?:input|include)(?![A-Za-z])', text):
            if match.start() < cursor:
                continue
            append(text[cursor:match.start()], path, line + text[:cursor].count('\n'))
            pos = match.end()
            while pos < len(text) and text[pos].isspace():
                pos += 1
            target, pos = group(text, pos)
            if not target or re.search(r'[\\#$%{}]', target):
                raise CheckError(f'INPUT {path}: include must have a literal path')
            child = base / target
            if not child.suffix:
                child = child.with_suffix('.tex')
            visit(child, (*stack, path))
            append('\n', path, line + text[:pos].count('\n'))
            cursor = pos
        append(text[cursor:], path, line + text[:cursor].count('\n'))

    visit(entry, (), True)
    return Source(''.join(chunks), spans, list(comments.values()))


def main_guard(function):
    try:
        return function()
    except (CheckError, OSError, UnicodeError) as error:
        print(f'FAIL {error}')
        return 1
