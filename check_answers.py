#!/usr/bin/env python3
"""Compare answer, exam level and difficulty; audit score-weighted levels."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
from check_points import points, records
from tex_source import CheckError, commands, load_source, main_guard

LEVELS = set('ABCD')
DIFFICULTIES = {'基础', '中档', '较难'}


def entries(source, environment, macro):
    begins = list(re.finditer(r'\\begin\s*\{' + environment + r'\}', source.text))
    ends = list(re.finditer(r'\\end\s*\{' + environment + r'\}', source.text))
    if len(begins) != 1 or len(ends) != 1 or begins[0].end() > ends[0].start():
        raise CheckError(f'EMPTY/STRUCTURE require exactly one {environment} environment')
    result = {}
    for start, end, (identifier, answer, level, difficulty) in commands(source, macro, 4):
        if not (begins[0].end() <= start and end <= ends[0].start()):
            raise CheckError(f'STRUCTURE {macro} outside {environment}: {source.location(start)}')
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', identifier):
            raise CheckError(f'ID invalid identifier {identifier!r}')
        if identifier in result:
            raise CheckError(f'DUPLICATE {environment}: {identifier}')
        if answer not in LEVELS:
            raise CheckError(f'ANSWER {identifier}: expected A/B/C/D')
        if level not in LEVELS:
            raise CheckError(f'EXAM_LEVEL {identifier}: expected A/B/C/D')
        if difficulty not in DIFFICULTIES:
            raise CheckError(f'DIFFICULTY {identifier}: expected 基础/中档/较难')
        result[identifier] = (answer, level, difficulty)
    if not result:
        raise CheckError(f'EMPTY no {macro} found')
    return result


def decimal(text, label):
    try:
        result = Decimal(str(text))
    except (InvalidOperation, ValueError) as error:
        raise CheckError(f'CONFIG {label}: invalid number') from error
    if not result.is_finite():
        raise CheckError(f'CONFIG {label}: number must be finite')
    return result


def targets(args):
    if args.profile:
        try:
            profiles = json.loads(Path(args.profiles).read_text(encoding='utf-8-sig'))
            values = profiles[args.profile]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CheckError(f'CONFIG cannot load exam-level profile {args.profile!r}: {error}') from error
    else:
        pairs = args.level_targets.split(',')
        if any(not re.fullmatch(r'[ABCD]=\d+(?:\.\d+)?', item.strip()) for item in pairs):
            raise CheckError('CONFIG targets must look like A=20,B=30,C=30,D=20')
        if len(pairs) != 4:
            raise CheckError('CONFIG exactly four level targets are required')
        values = dict(item.strip().split('=') for item in pairs)
    if not isinstance(values, dict) or set(values) != LEVELS:
        raise CheckError('CONFIG exam-level targets require exactly A/B/C/D')
    result = {level: decimal(value, level) for level, value in values.items()}
    if any(value < 0 or value > 100 for value in result.values()) or sum(result.values()) != 100:
        raise CheckError('CONFIG percentages must be in 0..100 and sum to 100')
    return result


def level_scores(source, key):
    questions = records(source, 'QuestionPoints', 3)
    subs = records(source, 'SubquestionPoints', 3)
    if not questions:
        raise CheckError('SCORES missing QuestionPoints for weighted exam-level distribution')
    if questions.keys() & subs.keys():
        raise CheckError('DUPLICATE question/subquestion IDs must be globally distinct')
    children = defaultdict(dict)
    for identifier, (parent, score) in subs.items():
        if parent not in questions:
            raise CheckError(f'SCORES unknown subquestion parent {parent}')
        children[parent][identifier] = score
    totals = list(commands(source, 'ExamTotal', 1))
    full = sum(row[-1] for row in questions.values())
    if len(totals) != 1 or points(totals[0][2][0]) != full or full <= 0:
        raise CheckError('SCORES one positive ExamTotal must equal QuestionPoints sum')
    selected = {}
    for identifier, (_, score) in questions.items():
        if children[identifier]:
            if sum(children[identifier].values()) != score:
                raise CheckError(f'SCORES subquestion sum does not match {identifier}')
            if identifier in key:
                if key.keys() & children[identifier].keys():
                    raise CheckError(f'SCORES double counting parent and child answers: {identifier}')
                selected[identifier] = score
            else:
                for child, child_score in children[identifier].items():
                    if child not in key:
                        raise CheckError(f'MISSING exam-level record for subquestion {child}')
                    selected[child] = child_score
        elif identifier in key:
            selected[identifier] = score
        else:
            raise CheckError(f'MISSING exam-level record for question {identifier}')
    if selected.keys() != key.keys():
        raise CheckError(f'MISSING/UNKNOWN answer-to-score IDs: {sorted(selected.keys() ^ key.keys())}')
    by_level = {level: Decimal(0) for level in 'ABCD'}
    for identifier, score in selected.items():
        by_level[key[identifier][1]] += score
    return by_level, full


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('--max-spread', type=int, default=1,
                        help='maximum difference between single-choice answer counts (default: 1)')
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--profile', help='exam-level profile name from JSON')
    selection.add_argument('--level-targets', help='explicit exam-level targets, e.g. A=20,B=30,C=30,D=20')
    parser.add_argument('--profiles', default=str(Path(__file__).parent / 'config/level_profiles.json'))
    parser.add_argument('--level-tolerance', default='8', help='percentage points, default: 8')
    args = parser.parse_args()
    if args.max_spread < 0:
        raise CheckError('ANSWER_DISTRIBUTION --max-spread must be nonnegative')
    target = targets(args)
    tolerance = decimal(args.level_tolerance, 'tolerance')
    if not 0 <= tolerance <= 100:
        raise CheckError('CONFIG level tolerance must be in 0..100 percentage points')
    source = load_source(args.source)
    key = entries(source, 'answerkey', 'AnswerKeyEntry')
    detail = entries(source, 'detailedanswers', 'AnswerDetail')
    errors = []
    for identifier in sorted(key.keys() | detail.keys()):
        if identifier not in key or identifier not in detail:
            errors.append(f'MISSING {identifier}: key={identifier in key}, detail={identifier in detail}')
            continue
        for index, label in enumerate(('ANSWER', 'EXAM_LEVEL', 'DIFFICULTY')):
            if key[identifier][index] != detail[identifier][index]:
                errors.append(f'{label} {identifier}: key={key[identifier][index]!r}, detail={detail[identifier][index]!r}')
    counts = Counter({letter: 0 for letter in 'ABCD'})
    for answer, _, _ in key.values():
        counts[answer] += 1
    print('ANSWER_DISTRIBUTION ' + ' '.join(f'{letter}={counts[letter]}' for letter in 'ABCD'))
    spread = max(counts.values()) - min(counts.values())
    if spread > args.max_spread:
        errors.append(f'ANSWER_DISTRIBUTION spread={spread} exceeds {args.max_spread}')
    try:
        by_level, full = level_scores(source, key)
        for level in 'ABCD':
            actual = by_level[level] * 100 / full
            print(f'LEVEL_DISTRIBUTION {level}: points={by_level[level]}/{full}; '
                  f'actual={actual:.2f}%; target={target[level]}%; tolerance=±{tolerance}pp')
            if abs(actual - target[level]) > tolerance:
                errors.append(f'LEVEL_DISTRIBUTION {level}: {actual:.2f}% outside '
                              f'{target[level]}% ±{tolerance} percentage points')
    except CheckError as error:
        errors.append(str(error))
    if errors:
        print('\n'.join('FAIL ' + error for error in errors))
        return 1
    print(f'PASS {len(key)} answers, exam levels and difficulty labels agree; weighted level distribution within tolerance')
    return 0


if __name__ == '__main__':
    raise SystemExit(main_guard(main))
