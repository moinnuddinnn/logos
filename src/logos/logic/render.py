"""Presentation-only rendering of parsed LOGOS formulas."""

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Not
from logos.logic.first_order import Conn, Eq, Fun, Neg, Pred, Quant, Quantifier, Truth, Var
from logos.parser import parse
from logos.parser.first_order import parse_formula

_PRECEDENCE = {
    BinaryOp.IFF: 1,
    BinaryOp.IMPLIES: 2,
    BinaryOp.OR: 3,
    BinaryOp.AND: 4,
}

_LATEX = {
    BinaryOp.IFF: r"\leftrightarrow",
    BinaryOp.IMPLIES: r"\to",
    BinaryOp.OR: r"\lor",
    BinaryOp.AND: r"\land",
}


def format_math(node, *, latex=False, arithmetic=False):
    """Render a formula without changing its syntax tree or theory."""

    def name(value):
        if not latex:
            return value

        escaped = value.replace('_', r'\_')

        if len(value) == 1 and value.isalpha():
            return escaped

        return r'\mathrm{' + escaped + '}'

    def group(text, precedence, context):
        return '(' + text + ')' if precedence < context else text

    def numeral(term):
        count = 0

        while isinstance(term, Fun) and term.name == 'succ' and len(term.args) == 1:
            term = term.args[0]
            count += 1

        if term == Fun('zero') and count <= 60:
            return count

        return None

    def term(node, bound, context=0):
        if isinstance(node, Var):
            return ('' if node.name in bound else '?') + name(node.name)

        if arithmetic:
            number = numeral(node)

            if number is not None:
                return str(number)

            if node.name in {'add', 'mul'} and len(node.args) == 2:
                precedence = 1 if node.name == 'add' else 2
                op = '+' if node.name == 'add' else (r'\times' if latex else '×')

                left, right = node.args

                lhs = term(left, bound, precedence)
                rhs = term(right, bound, precedence + 1)

                return group(f'{lhs} {op} {rhs}', precedence, context)

        if not node.args:
            return name(node.name) + ('()' if node.name in bound else '')

        arguments = ', '.join(term(arg, bound) for arg in node.args)

        return name(node.name) + '(' + arguments + ')'

    def formula(node, bound, context=0):
        if isinstance(node, Atom):
            return name(node.name)

        if isinstance(node, Pred):
            args = ', '.join(term(arg, bound) for arg in node.args)
            return name(node.name) + ('(' + args + ')' if node.args else '')

        if isinstance(node, (Constant, Truth)):
            if latex:
                return r'\top' if node.value else r'\bot'

            return '⊤' if node.value else '⊥'

        if isinstance(node, Eq):
            text = f'{term(node.left, bound)} = {term(node.right, bound)}'
            return group(text, 6, context)

        if isinstance(node, (Not, Neg)):
            op = r'\neg ' if latex else '¬'

            operand = formula(
                node.operand,
                bound,
                7 if isinstance(node.operand, Eq) else 5,
            )

            return group(op + operand, 5, context)

        if isinstance(node, (Binary, Conn)):
            precedence = _PRECEDENCE[node.op]
            right_assoc = node.op == BinaryOp.IMPLIES

            left = formula(
                node.left,
                bound,
                precedence + int(right_assoc),
            )

            right = formula(
                node.right,
                bound,
                precedence + int(not right_assoc),
            )

            op = _LATEX[node.op] if latex else node.op.value

            return group(f'{left} {op} {right}', precedence, context)

        if isinstance(node, Quant):
            universal = node.kind == Quantifier.FORALL

            if latex:
                op = r'\forall' if universal else r'\exists'
            else:
                op = '∀' if universal else '∃'

            variable = node.variable.name

            body = formula(node.body, bound | {variable})

            return group(f'{op} {name(variable)}, {body}', 0, context)

        raise TypeError('Expected a formula AST')

    return formula(node, frozenset())


def render_formula(source, mode):
    """Parse using the selected calculus, then render Unicode and LaTeX."""

    node = parse(source) if mode == 'prop' else parse_formula(source)

    arithmetic = mode in {'pa', 'recursive', 'mathlib'}

    return {
        'unicode': format_math(node, arithmetic=arithmetic),
        'latex': format_math(node, latex=True, arithmetic=arithmetic),
    }


def certificate_renderings(certificate, mode):
    """Bounded display-only sidecar; never modify the original certificate."""

    rendered = {}
    remaining = 64000

    stack = list(certificate.get('lines', []))

    if certificate.get('proof'):
        stack.append(certificate['proof'])

    for _ in range(4096):
        if not stack or len(rendered) >= 512 or remaining <= 0:
            break

        node = stack.pop()
        stack.extend(node.get('children', []))

        source = node.get('formula')

        if not isinstance(source, str) or source in rendered or len(source) > 4000:
            continue

        remaining -= len(source)

        try:
            rendered[source] = render_formula(source, mode)['unicode']
        except (ValueError, RecursionError):
            # A display limit must not invalidate an already checked proof.
            continue

    return rendered
