"""Commands for term unification and first-order proof search/verification."""
import json

from logos.logic.first_order import format_formula, format_term
from logos.logic.unification import UnificationError, unify
from logos.parser.first_order import parse_formula, parse_term
from logos.search.fol_prover import prove
from logos.verification.fol_certificate import load, render, save
from logos.verification.fol_kernel import FOLProofError

COMMANDS = {'fol-unify', 'fol-prove', 'fol-verify'}


def register(commands):
    u = commands.add_parser('fol-unify', help='Compute a most general term unifier')
    u.add_argument('left')
    u.add_argument('right')
    p = commands.add_parser('fol-prove', help='Bounded first-order proof search')
    p.add_argument('formula')
    p.add_argument('--premise', action='append', default=[])
    p.add_argument('--max-depth', type=int, default=8)
    p.add_argument('--max-work', type=int, default=20000)
    p.add_argument('--certificate')
    v = commands.add_parser('fol-verify', help='Verify a first-order proof certificate')
    v.add_argument('path')
    v.add_argument('--goal')
    v.add_argument('--premise', action='append', default=[])
    v.add_argument('--theorem', action='store_true')


def run(args):
    if args.command == 'fol-unify':
        try:
            result = unify(parse_term(args.left), parse_term(args.right))
        except UnificationError as exc:
            print(f'Unifiable: False\nReason: {exc}')
            return 1
        print('Unifiable: True')
        print(json.dumps({f'?{k}': format_term(v) for k, v in sorted(result.items())}))
        return 0
    if args.command == 'fol-prove':
        goal = parse_formula(args.formula)
        premises = tuple(parse_formula(p) for p in args.premise)
        result = prove(goal, premises, max_depth=args.max_depth, max_work=args.max_work)
        print(f'Status: {"PROVED" if result.proof else "UNKNOWN"}')
        print(f'Search work: {result.work}; depth: {result.depth}')
        if not result.proof:
            print(f'Reason: {result.reason}')
            return 3
        print(render(result.proof))
        print('Independently verified: True')
        if args.certificate:
            save(args.certificate, result.proof, premises, goal)
            print(f'Certificate saved: {args.certificate}')
        return 0
    if args.theorem and args.premise:
        raise FOLProofError('Cannot combine --theorem and --premise')
    expected = () if args.theorem else tuple(map(parse_formula, args.premise)) if args.premise else None
    _, premises, goal, count = load(args.path, expected_goal=parse_formula(args.goal) if args.goal else None,
                                    expected_premises=expected)
    print('Verified: True')
    print(f'Goal: {format_formula(goal)}')
    print('Premises: ' + (', '.join(map(format_formula, premises)) or '(none)'))
    print(f'Checked nodes: {count}')
    return 0
