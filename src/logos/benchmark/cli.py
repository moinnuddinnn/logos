"""Benchmark generation and comparative evaluation commands."""
import hashlib
import json
from pathlib import Path

from logos.benchmark.runner import benchmark
from logos.benchmark.suite import generate_suite, load_suite

COMMANDS = {'benchmark-generate', 'benchmark-run'}


def register(commands):
    gen = commands.add_parser('benchmark-generate', help='Generate fresh semantic benchmark')
    gen.add_argument('--output', required=True)
    gen.add_argument('--count', type=int, default=50)
    gen.add_argument('--seed', type=int, default=2026)
    gen.add_argument('--exclude-dataset')
    run = commands.add_parser('benchmark-run', help='Compare proof search strategies')
    run.add_argument('path')
    run.add_argument('--output', required=True)
    run.add_argument('--ann-model')
    run.add_argument('--rl-model')
    run.add_argument('--seeds', type=int, nargs='+', default=[42])
    run.add_argument('--simulations', type=int, default=128)
    run.add_argument('--cache-size', type=int, default=4096)
    run.add_argument('--max-states', type=int, default=10000)
    run.add_argument('--max-depth', type=int, default=12)
    run.add_argument('--max-lines', type=int, default=2000)
    run.add_argument('--max-atoms', type=int, default=12)
    run.add_argument('--memory', action='store_true')


def run(args):
    output = Path(args.output)
    if output.exists():
        raise ValueError('Output already exists')
    if args.command == 'benchmark-generate':
        report = generate_suite(args.count, args.seed, args.exclude_dataset)
    else:
        ann = rl = None
        if args.ann_model:
            from logos.neural.search_policy import NeuralPolicy
            ann = NeuralPolicy(args.ann_model)
        if args.rl_model:
            from logos.neural.rl_policy import ActorCritic
            rl = ActorCritic.load(args.rl_model)
        limits = {k: getattr(args, k) for k in
                  ('max_states', 'max_depth', 'max_lines', 'max_atoms')}
        report = benchmark(load_suite(args.path), ann=ann, rl=rl, seeds=args.seeds,
                           simulations=args.simulations, capacity=args.cache_size,
                           memory=args.memory, **limits)
        report['sha256'] = {k: hashlib.sha256(Path(v).read_bytes()).hexdigest()
                            for k, v in (('suite', args.path), ('ann', args.ann_model),
                                         ('rl', args.rl_model)) if v is not None}
        print(json.dumps(report['summary'], indent=2, allow_nan=False))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(f'Saved: {output}')
    return 0
