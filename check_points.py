#!/usr/bin/env python3
"""Check total -> major -> question -> optional subquestion -> scoring steps."""
import argparse
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import re
from tex_source import CheckError, commands, load_source, main_guard


def points(text):
    if not re.fullmatch(r'\d+(?:\.\d+)?', text):
        raise CheckError(f'POINTS expected nonnegative decimal literal, got {text!r}')
    try:
        value = Decimal(text)
    except InvalidOperation as error:
        raise CheckError(f'POINTS invalid score {text!r}') from error
    if not value.is_finite():
        raise CheckError('POINTS score must be finite')
    return value


def records(source, name, arity):
    rows = {}
    for _, _, args in commands(source, name, arity):
        identifier = args[0]
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', identifier):
            raise CheckError(f'ID invalid identifier {identifier!r}')
        if identifier in rows:
            raise CheckError(f'DUPLICATE {name}: {identifier}')
        rows[identifier] = (*args[1:-1], points(args[-1]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    args = parser.parse_args()
    source = load_source(args.source)
    totals = list(commands(source, 'ExamTotal', 1))
    if len(totals) != 1:
        raise CheckError('EMPTY/TOTAL require exactly one ExamTotal')
    total = points(totals[0][2][0])
    majors = records(source, 'MajorQuestion', 3)
    questions = records(source, 'QuestionPoints', 3)
    subs = records(source, 'SubquestionPoints', 3)
    if not majors or not questions:
        raise CheckError('EMPTY require major questions and QuestionPoints')
    if questions.keys() & subs.keys():
        raise CheckError('DUPLICATE question/subquestion IDs must be globally distinct')
    steps = defaultdict(dict)
    for _, _, (parent, step, score) in commands(source, 'StepPoints', 3):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', step):
            raise CheckError(f'ID invalid step {step!r}')
        if step in steps[parent]:
            raise CheckError(f'DUPLICATE StepPoints: {parent}/{step}')
        steps[parent][step] = points(score)
    errors = []
    if sum(row[-1] for row in majors.values()) != total:
        errors.append(f'TOTAL major sum={sum(row[-1] for row in majors.values())}, paper={total}')
    grouped = defaultdict(list)
    for identifier, (parent, score) in questions.items():
        if parent not in majors:
            errors.append(f'PARENT question {identifier}: unknown major {parent}')
        grouped[parent].append(score)
    for identifier, row in majors.items():
        if identifier not in grouped or sum(grouped[identifier]) != row[-1]:
            errors.append(f'QUESTIONS {identifier}: sum={sum(grouped[identifier])}, full={row[-1]}')
    children = defaultdict(list)
    for identifier, (parent, score) in subs.items():
        if parent not in questions:
            errors.append(f'PARENT subquestion {identifier}: unknown question {parent}')
        children[parent].append(score)
    leaves = {}
    for identifier, (_, score) in questions.items():
        if identifier in children:
            if sum(children[identifier]) != score:
                errors.append(f'SUBQUESTIONS {identifier}: sum={sum(children[identifier])}, full={score}')
            if identifier in steps:
                errors.append(f'STEPS {identifier}: use either direct steps or subquestions, never both')
        else:
            leaves[identifier] = score
    leaves.update({identifier: score for identifier, (_, score) in subs.items()})
    for identifier, full in leaves.items():
        step_sum = sum(steps[identifier].values())
        if not steps[identifier] or step_sum != full:
            errors.append(f'STEPS {identifier}: sum={step_sum}, full={full}; explicit steps required')
    for parent in steps.keys() - leaves.keys():
        errors.append(f'PARENT steps reference unknown/non-leaf question: {parent}')
    if errors:
        print('\n'.join('FAIL ' + error for error in errors))
        return 1
    print(f'PASS total={total}; {len(majors)} major(s), {len(questions)} question(s), '
          f'{len(subs)} subquestion(s); all scoring steps sum correctly')
    return 0


if __name__ == '__main__':
    raise SystemExit(main_guard(main))
