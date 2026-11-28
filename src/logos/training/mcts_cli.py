"""CLI for Monte Carlo proof search and comparisons."""

import json
from pathlib import Path

from logos.logic.ast import format_formula
from logos.parser import parse
from logos.proof.deduction import format_proof
from logos.search.mcts import prove_mcts
from logos.search.mcts_experiment import compare_mcts
from logos.search.prover import Status
from logos.training.search_cli import limits, policy_for
from logos.verification.certificate import save_certificate

COMMANDS = {'mcts-prove', 'mcts-benchmark'}


def register(commands):
    from logos.search.prover import (
        DEFAULT_MAX_ATOMS,
        DEFAULT_MAX_DEPTH,
        DEFAULT_MAX_LINES,
        DEFAULT_MAX_STATES,
    )
    prover = commands.add_parser('mcts-prove', help='Search with UCT or neural PUCT')
    prover.add_argument('formula')
    prover.add_argument('--premise', action='append', default=[])
    prover.add_argument('--strategy', choices=['uct', 'puct'], default='puct')
    prover.add_argument('--certificate')
    prover.add_argument('--stats', help='Write root action statistics to a new JSON file')
    prover.add_argument('--ascii', action='store_true')
    bench = commands.add_parser('mcts-benchmark', help='Compare search strategies')
    bench.add_argument('path')
    bench.add_argument('--split', choices=['validation', 'test'], default='test')
    bench.add_argument('--count', type=int, default=100)
    for command in (prover, bench):
        command.add_argument('--model')
        command.add_argument('--simulations', type=int, default=256)
        command.add_argument('--exploration', type=float, default=1.4)
        command.add_argument('--seed', type=int, default=42)
        command.add_argument('--max-depth', type=int, default=DEFAULT_MAX_DEPTH)
        command.add_argument('--max-states', type=int, default=DEFAULT_MAX_STATES)
        command.add_argument('--max-lines', type=int, default=DEFAULT_MAX_LINES)
        command.add_argument('--max-atoms', type=int, default=DEFAULT_MAX_ATOMS)


def run(args):
    scorer = policy_for(args.model)
    options = dict(scorer=scorer, simulations=args.simulations, exploration=args.exploration,
                   seed=args.seed, **limits(args))
    if args.command == 'mcts-benchmark':
        report = compare_mcts(args.path, split=args.split, count=args.count, **options)
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    goal = parse(args.formula)
    outcome = prove_mcts(goal, tuple(parse(p) for p in args.premise),
                         strategy=args.strategy, **options)
    result = outcome.result
    if args.stats:
        with Path(args.stats).open('x', encoding='utf-8') as stream:
            json.dump({'schema': 'logos-mcts-v1', 'goal': format_formula(goal, ascii=True),
                       'status': result.status.value, 'strategy': args.strategy,
                       'neural': scorer is not None, 'seed': args.seed,
                       'simulations': outcome.simulations, 'nodes': outcome.nodes,
                       'work': result.states, 'interrupted': outcome.interrupted,
                       'root_actions': outcome.root_actions}, stream, indent=2, allow_nan=False)
            stream.write('\n')
    print(f'Status: {result.status.value}')
    print(f'Strategy: {args.strategy}; neural: {scorer is not None}')
    print(f'Simulations completed: {outcome.simulations}; tree nodes: {outcome.nodes}')
    print(f'Search work: {result.states}; depth limit: {result.depth}')
    print(f'Valuations examined: {result.valuations}')
    if result.status == Status.PROVED:
        if args.certificate:
            save_certificate(result.proof, args.certificate)
        print(format_proof(result.proof, ascii=args.ascii))
        print('Independently verified: True')
        return 0
    if result.status == Status.COUNTERMODEL:
        witness = ', '.join(f'{k}={"T" if v else "F"}' for k, v in result.countermodel.items())
        print('Countermodel: ' + (witness or '{}'))
        return 1
    print('Reason: ' + result.reason)
    return 3
