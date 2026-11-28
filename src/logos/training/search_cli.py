"""Optional ANN-guided search CLI and trace export."""

import json
from pathlib import Path

from logos.search.actions import Trace
from logos.search.prover import (
    DEFAULT_MAX_ATOMS,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_LINES,
    DEFAULT_MAX_STATES,
)


def register(commands):
    benchmark = commands.add_parser('search-benchmark', help='Compare guided and unguided search')
    benchmark.add_argument('path', help='Original audited dataset directory')
    benchmark.add_argument('--model', required=True)
    benchmark.add_argument('--split', choices=['validation', 'test'], default='test')
    benchmark.add_argument('--count', type=int, default=100)
    benchmark.add_argument('--max-depth', type=int, default=DEFAULT_MAX_DEPTH)
    benchmark.add_argument('--max-states', type=int, default=DEFAULT_MAX_STATES)
    benchmark.add_argument('--max-lines', type=int, default=DEFAULT_MAX_LINES)
    benchmark.add_argument('--max-atoms', type=int, default=DEFAULT_MAX_ATOMS)


def limits(args):
    return {name: getattr(args, name) for name in
            ('max_depth', 'max_states', 'max_lines', 'max_atoms')}


def policy_for(path):
    if path is None:
        return None
    from logos.neural.search_policy import NeuralPolicy
    return NeuralPolicy(path)


def save_trace(path, trace: Trace, result):
    document = {'schema': 'logos-search-trace-v1', 'status': result.status.value,
                'work': result.states, 'depth': result.depth, 'dropped': trace.dropped,
                'decisions': trace.decisions}
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(document, stream, indent=2, allow_nan=False)
        stream.write('\n')


def run(args):
    from logos.search.experiment import compare
    scorer = policy_for(args.model)
    report = compare(args.path, scorer, split=args.split, count=args.count, **limits(args))
    report['policy_calls'] = scorer.calls
    report['encoding_fallbacks'] = scorer.fallbacks
    print(json.dumps(report, indent=2))
