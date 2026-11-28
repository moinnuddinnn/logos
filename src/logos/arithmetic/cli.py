"""Arithmetic theory inspection, proving, normalization and verification commands."""
from logos.arithmetic import certificate, prover
from logos.arithmetic.theory import THEORIES, base_axioms
from logos.logic.first_order import format_formula, format_term
from logos.parser.first_order import parse_formula, parse_term
from logos.verification.fol_certificate import render
from logos.verification.fol_kernel import verify

COMMANDS = {'pa-axioms', 'pa-prove', 'pa-normalize', 'pa-verify'}


def register(commands):
    for name in sorted(COMMANDS):
        p = commands.add_parser(name, help=name.replace('-', ' '))
        p.add_argument('--theory', choices=THEORIES, default='pa')
        if name == 'pa-verify':
            p.add_argument('path')
            p.add_argument('--goal')
        elif name != 'pa-axioms':
            p.add_argument('expression')
            p.add_argument('--max-work', type=int, default=20000)
            p.add_argument('--certificate')
            p.add_argument('--show-proof', action='store_true')


def run(args):
    theory = args.theory
    print(f'Theory: {theory}')
    if args.command == 'pa-axioms':
        for axiom in base_axioms(theory):
            print(format_formula(axiom))
        print('Induction schema: ' + ('enabled' if theory == 'pa' else 'disabled'))
        return 0
    if args.command == 'pa-verify':
        _, premises, goal, checked = certificate.load(
            args.path, theory=theory, expected_goal=parse_formula(args.goal) if args.goal else None,
        )
        print(f'Verified: True\nGoal: {format_formula(goal)}')
        print(f'Admitted theory premises: {len(premises)}; checked nodes: {checked}')
        return 0
    if args.command == 'pa-prove':
        result = prover.prove(parse_formula(args.expression), theory=theory, max_work=args.max_work)
    else:
        result = prover.normalize(parse_term(args.expression), theory=theory, max_work=args.max_work)
    print(f'Status: {"PROVED" if result.proof else "UNKNOWN"}\nSearch work: {result.work}')
    if result.proof is None:
        print(f'Reason: {result.reason}')
        return 3
    proof = result.proof
    print(f'Goal: {format_formula(proof.formula)}')
    if args.command == 'pa-normalize':
        print(f'Normal form: {format_term(proof.formula.right)}')
    checked = verify(proof, result.premises, proof.formula)
    print(f'Admitted theory premises: {len(result.premises)}; checked nodes: {checked}')
    if args.show_proof:
        print(render(proof))
    print('Independently verified: True')
    if args.certificate:
        certificate.save(args.certificate, proof, result.premises, proof.formula, theory=theory)
        print(f'Certificate saved: {args.certificate}')
    return 0
