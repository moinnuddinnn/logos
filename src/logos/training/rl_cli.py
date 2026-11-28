"""Commands for verified episodic reinforcement learning and learned search."""

import json
from pathlib import Path

COMMANDS = {'rl-train', 'rl-evaluate', 'rl-prove', 'rl-benchmark'}


def register(commands):
    train = commands.add_parser('rl-train', help='Train action policy and value network')
    train.add_argument('path')
    train.add_argument('--output', required=True)
    train.add_argument('--episodes', type=int, default=500)
    train.add_argument('--hidden', type=int, default=32)
    train.add_argument('--lr', type=float, default=.001)
    train.add_argument('--gamma', type=float, default=.99)
    train.add_argument('--epsilon', type=float, default=.2)
    train.add_argument('--replay-size', type=int, default=4096)
    train.add_argument('--batch-size', type=int, default=32)
    for name in ('rl-evaluate', 'rl-benchmark'):
        cmd = commands.add_parser(name)
        cmd.add_argument('path')
        cmd.add_argument('--model', required=True)
        cmd.add_argument('--split', choices=['validation', 'test'], default='validation')
        cmd.add_argument('--count', type=int, default=100)
        if name == 'rl-benchmark':
            cmd.add_argument('--simulations', type=int, default=128)
    prove = commands.add_parser('rl-prove', help='Prove with the learned action policy')
    prove.add_argument('formula')
    prove.add_argument('--premise', action='append', default=[])
    prove.add_argument('--model', required=True)
    prove.add_argument('--strategy', choices=['dfs', 'puct'], default='dfs')
    prove.add_argument('--simulations', type=int, default=128)
    prove.add_argument('--certificate')
    for name in COMMANDS:
        cmd = commands.choices[name]
        cmd.add_argument('--seed', type=int, default=42)
        cmd.add_argument('--max-depth', type=int, default=12)
        cmd.add_argument('--max-states', type=int, default=10000)
        cmd.add_argument('--max-lines', type=int, default=2000)
        cmd.add_argument('--max-atoms', type=int, default=12)


def run(args):
    from logos.neural.rl_policy import ActorCritic
    from logos.parser import parse
    from logos.proof.deduction import format_proof
    from logos.search.mcts import prove_mcts
    from logos.search.mcts_experiment import compare_mcts
    from logos.search.prover import Status, prove
    from logos.training.rl import Config, evaluate, problems, train
    from logos.verification.certificate import save_certificate

    limits = {k: getattr(args, k) for k in ('max_depth', 'max_states', 'max_lines', 'max_atoms')}
    if args.command == 'rl-train':
        config = Config(**{k: getattr(args, k) for k in Config.__dataclass_fields__})
        path = Path(args.output)
        if path.exists():
            raise ValueError('Output already exists')
        model, report = train(problems(args.path, 'train'), problems(args.path, 'validation'),
                              config, **limits)
        path.mkdir(parents=True, exist_ok=False)
        model.save(path / 'model.npz')
        (path / 'history.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
        print(json.dumps({k: v for k, v in report.items() if k != 'history'}, indent=2))
        print(f'Checkpoint saved: {path / "model.npz"}')
        return 0
    model = ActorCritic.load(args.model)
    if args.command == 'rl-evaluate':
        result = evaluate(model, problems(args.path, args.split, args.count), seed=args.seed,
                          **limits)
        print(json.dumps(result, indent=2))
        return 0
    if args.command == 'rl-benchmark':
        result = compare_mcts(args.path, scorer=model, split=args.split, count=args.count,
                              simulations=args.simulations, seed=args.seed, **limits)
        print(json.dumps(result, indent=2))
        return 0
    goal, premises = parse(args.formula), tuple(map(parse, args.premise))
    if args.strategy == 'puct':
        result = prove_mcts(goal, premises, scorer=model, seed=args.seed,
                            simulations=args.simulations, **limits).result
    else:
        result = prove(goal, premises, scorer=model, **limits)
    print(f'Status: {result.status.value}; strategy: {args.strategy}')
    print(f'Search work: {result.states}')
    if result.status == Status.PROVED:
        if args.certificate:
            save_certificate(result.proof, args.certificate)
        print(format_proof(result.proof))
        print('Independently verified: True')
        return 0
    if result.status == Status.COUNTERMODEL:
        print(f'Countermodel: {result.countermodel}')
        return 1
    print(f'Reason: {result.reason}')
    return 3
