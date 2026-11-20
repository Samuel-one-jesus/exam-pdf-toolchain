#!/usr/bin/env python3
"""Check literal mhchem reactions for element and charge conservation."""
import argparse
import ast
from collections import Counter
import re
from sympy import Rational, Symbol, expand
from tex_source import CheckError, commands, group, load_source, main_guard

ELEMENTS = set('H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og'.split())
ARROW = re.compile(r'<=>|->')
N = Symbol('n', integer=True, positive=True)


def polynomial(text):
    """Parse a small arithmetic grammar into SymPy objects without eval/sympify."""
    text = re.sub(r'(?<=\d)n', '*n', text.strip()).replace('^', '**')
    if len(text) > 120 or not re.fullmatch(r'[0-9n.+*/()\s-]+', text):
        raise CheckError(f'PARSE unsupported symbolic expression {text!r}')
    try:
        tree = ast.parse(text, mode='eval')
    except SyntaxError as error:
        raise CheckError(f'PARSE invalid symbolic expression {text!r}') from error
    if len(list(ast.walk(tree))) > 64:
        raise CheckError('PARSE symbolic expression too complex')

    def convert(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Rational(ast.get_source_segment(text, node))
        if isinstance(node, ast.Name) and node.id == 'n':
            return N
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = convert(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div) and right.is_number and right != 0:
                return left / right
            if (isinstance(node.op, ast.Pow) and right.is_Integer
                    and 0 <= right <= 8):
                return left ** int(right)
        raise CheckError(f'PARSE unsupported symbolic operation in {text!r}')

    result = expand(convert(tree.body))
    if result.is_finite is False or result.is_nonpositive is True:
        raise CheckError('PARSE coefficient/subscript must be positive and finite')
    return result


def count_formula(formula):
    """Recursive bracket parser; consumes the complete input or fails."""
    position = 0

    def number(allow_bare_n=False):
        nonlocal position
        if position < len(formula) and formula[position] == '_':
            position += 1
            if position < len(formula) and formula[position] == '{':
                expression, position = group(formula, position)
                return polynomial(expression)
            match = re.match(r'\d+n?|n', formula[position:])
            if not match:
                raise CheckError('PARSE expected numeric/symbolic subscript')
        else:
            match = re.match(r'\d+n?|n' if allow_bare_n else r'\d+n?', formula[position:])
        if not match:
            return 1
        position += len(match[0])
        return polynomial(match[0])

    def sequence(closer=None):
        nonlocal position
        result = Counter()
        found = False
        while position < len(formula):
            char = formula[position]
            if char in ')]':
                if char != closer:
                    raise CheckError('PARSE mismatched formula brackets')
                break
            if char in '([':
                position += 1
                nested = sequence(')' if char == '(' else ']')
                if position >= len(formula):
                    raise CheckError('PARSE unclosed formula bracket')
                position += 1
                multiplier = number(allow_bare_n=True)
                for atom, count in nested.items():
                    result[atom] += count * multiplier
            else:
                match = re.match(r'[A-Z][a-z]?', formula[position:])
                if not match or match[0] not in ELEMENTS:
                    raise CheckError(f'PARSE unsupported formula near {formula[position:]!r}')
                position += len(match[0])
                result[match[0]] += number()
            found = True
        if not found:
            raise CheckError('PARSE empty formula/group')
        return result

    result = sequence()
    if position != len(formula):
        raise CheckError('PARSE trailing formula characters')
    return result


def species(raw):
    raw = re.sub(r'\((?:s|l|g|aq)\)', '', raw)
    raw = re.sub(r'(?:\s+v|[↑↓]|\^)\s*$', '', raw).strip()
    if re.search(r'\s[+-]$', raw):
        raise CheckError('PARSE dangling separator; ionic charge must attach to formula')
    coefficient = Rational(1)
    # mhchem's supported escape for a polymer subscript inside \ce.
    raw = re.sub(r'\$\s*(_(?:\{[0-9n+*/^().\s-]+\}|n|\d+))\s*\$', r'\1', raw)
    if raw.startswith('('):
        expression, end = group(raw, 0, '(', ')')
        if re.fullmatch(r'[0-9n+*/^().\s-]+', expression):
            coefficient = polynomial(expression)
            raw = raw[end:].lstrip()
    match = re.match(r'((?:\d+(?:/\d+|\.\d+)?)n?|n)\s*', raw)
    if match:
        coefficient *= polynomial(match[1])
        raw = raw[match.end():]
    raw = re.sub(r'\s+', '', raw)
    if raw == 'e-':
        return Counter(), -coefficient
    charge = 0
    charged = re.search(r'\^(?:\{(\d*)([+-])\}|(\d*)([+-]))$', raw)
    if charged:
        magnitude = int(charged[1] or charged[3] or '1')
        charge = magnitude * (1 if (charged[2] or charged[4]) == '+' else -1)
        raw = raw[:charged.start()]
    elif raw.endswith(('+', '-')):
        charge = 1 if raw[-1] == '+' else -1
        raw = raw[:-1]  # MnO4-: 4 stays a subscript.
    raw = raw.replace(r'\cdot', '.').replace('·', '.')
    total = Counter()
    for index, component in enumerate(raw.split('.')):
        multiplier = 1
        hydrate = re.match(r'(\d+)(?=[A-Z\[(])', component)
        if hydrate and index:
            multiplier = int(hydrate[1])
            component = component[hydrate.end():]
        for element, count in count_formula(component).items():
            total[element] += coefficient * multiplier * count
    return total, coefficient * charge


def side(text):
    text = re.sub(r'\((?:s|l|g|aq)\)', '', text)
    terms = []
    depth = []
    start = 0
    sign = 1
    for index, char in enumerate(text):
        if char in '([{':
            depth.append(char)
        elif char in ')]}':
            if not depth or '([{'.index(depth.pop()) != ')]}'.index(char):
                raise CheckError('PARSE mismatched species brackets')
        elif not depth and char in '+-':
            following = text[index+1:].lstrip()
            # A terminal sign is an ionic charge. In Na++Cl-, first + is
            # charge, second + separates species. Caret charges retain digits.
            delimiter = char == '+' and following and following[0] not in '+-'
            subtract = char == '-' and following and (
                (index > 0 and text[index-1].isspace() and text[index+1].isspace())
                or following[0].isdigit())
            if delimiter or subtract:
                terms.append((sign, text[start:index].strip()))
                sign = -1 if subtract else 1
                start = index + 1
    if depth:
        raise CheckError('PARSE unclosed species brackets')
    terms.append((sign, text[start:].strip()))
    atoms = Counter()
    charge = Rational(0)
    for multiplier, term in terms:
        if not term:
            raise CheckError('PARSE empty reaction term')
        counts, net_charge = species(term)
        for element, count in counts.items():
            atoms[element] += multiplier * count
        charge += multiplier * net_charge
    return atoms, charge


def check_equation(equation):
    arrows = list(ARROW.finditer(equation))
    if len(arrows) != 1:
        raise CheckError('PARSE expected one reaction arrow')
    arrow = arrows[0]
    left, right = equation[:arrow.start()], equation[arrow.end():]
    # Conditions attach directly to the arrow, never strip all square groups.
    for _ in range(2):
        if not right.startswith('['):
            break
        _, end = group(right, 0, '[', ']')
        right = right[end:]
    left_atoms, left_charge = side(left)
    right_atoms, right_charge = side(right)
    delta = {atom: str(expand(left_atoms[atom] - right_atoms[atom]))
             for atom in sorted(left_atoms.keys() | right_atoms.keys())
             if expand(left_atoms[atom] - right_atoms[atom]) != 0}
    errors = []
    if delta:
        errors.append(f'ATOMS left-minus-right={delta}')
    if expand(left_charge - right_charge) != 0:
        errors.append(f'CHARGE left={left_charge}, right={right_charge}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('--allow-empty', action='store_true')
    args = parser.parse_args()
    source = load_source(args.source)
    count = 0
    errors = []
    ce_commands = list(commands(source, 'ce', 1))
    directives = {}
    for comment in source.comments:
        if not re.match(r'chemcheck\b', comment.text):
            continue
        match = re.fullmatch(r'chemcheck:\s*skip\s+reason=(.*)', comment.text)
        location = f'{comment.path}:{comment.line}'
        if not comment.standalone or not match or not match[1].strip():
            errors.append(f'{location}: DIRECTIVE use a standalone % chemcheck: skip reason=<nonempty reason>')
            continue
        candidates = [start for start, _, (equation,) in ce_commands
                      if source.origin(start) == (comment.path, comment.line + 1)]
        # Exactly one literal \ce must start on the next physical source line.
        # File boundaries and blank lines never count as adjacency.
        if len(candidates) != 1:
            errors.append(f'{location}: DIRECTIVE must immediately precede exactly one \\ce reaction')
            continue
        candidate = candidates[0]
        equation = next(args[0] for start, _, args in ce_commands if start == candidate)
        if not ARROW.search(equation):
            errors.append(f'{location}: DIRECTIVE targets a non-reaction \\ce')
            continue
        directives[candidate] = match[1].strip()
    skipped = []
    for start, _, (equation,) in ce_commands:
        if not ARROW.search(equation):
            continue
        if start in directives:
            skipped.append(f'{source.location(start)}: reason={directives[start]}')
            continue
        count += 1
        try:
            problems = check_equation(equation)
        except CheckError as error:
            problems = [str(error)]
        errors.extend(f'{source.location(start)}: {problem}; \\ce{{{equation}}}' for problem in problems)
    print(f'SKIPPED {len(skipped)} equation(s) by directive')
    for message in skipped:
        print('SKIP ' + message)
    if not count and not skipped and not errors:
        if args.allow_empty:
            print('SKIP equations: no reaction arrows (--allow-empty)')
            return 0
        raise CheckError('EMPTY no equation with -> or <=> found')
    if errors:
        print('\n'.join('FAIL ' + error for error in errors))
        return 1
    print(f'PASS {count} equation(s): atoms and charge conserved')
    return 0


if __name__ == '__main__':
    raise SystemExit(main_guard(main))
