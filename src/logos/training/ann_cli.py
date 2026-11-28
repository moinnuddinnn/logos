"""Command line interface for the optional NumPy engine."""

import json
from pathlib import Path


def register(commands):
    check = commands.add_parser('ann-check', help='Numerically check backpropagation')
    check.add_argument('--seed', type=int, default=42)
    train = commands.add_parser('ann-train', help='Train the local inference-rule classifier')
    train.add_argument('path')
    train.add_argument('--output', required=True)
    train.add_argument('--hidden', type=int, nargs='+', default=[256, 128, 64])
    train.add_argument('--epochs', type=int, default=30)
    train.add_argument('--batch-size', type=int, default=32)
    train.add_argument('--lr', type=float, default=.001)
    train.add_argument('--optimizer', choices=['adam', 'sgd'], default='adam')
    train.add_argument('--seed', type=int, default=42)
    evaluate = commands.add_parser('ann-evaluate', help='Evaluate a saved classifier')
    evaluate.add_argument('path')
    evaluate.add_argument('--model', required=True)
    evaluate.add_argument('--split', choices=['validation', 'test'], default='test')


def run(args):
    import numpy as np

    from logos.neural.mlp import MLP, NeuralError, gradient_check
    from logos.training.ann import fit, load_data, load_model, metrics, save_model

    if args.command == 'ann-check':
        rng = np.random.default_rng(args.seed)
        error = gradient_check(MLP((4, 5, 3), args.seed), rng.normal(size=(6, 4)),
                               np.array([0, 1, 2, 1, 0, 2]), samples=100)
        print(f'Max gradient error: {error:.3e}')
        if error > 1e-6:
            raise NeuralError('Gradient check failed')
        print('Gradient check passed')
    elif args.command == 'ann-train':
        output = Path(args.output)
        if output.exists():
            raise NeuralError(f'Output already exists: {output}')
        data = load_data(args.path)

        def progress(row):
            print(f"Epoch {row['epoch']:03d} | train loss {row['train_loss']:.4f} | "
                  f"val loss {row['validation_loss']:.4f} | "
                  f"val accuracy {row['validation_accuracy']:.2%}")

        model, mean, scale, majority, report = fit(
            data, hidden=tuple(args.hidden), epochs=args.epochs, batch_size=args.batch_size,
            lr=args.lr, optimizer=args.optimizer, seed=args.seed, progress=progress,
        )
        output.mkdir(parents=True)
        save_model(output / 'model.npz', model, mean, scale, majority)
        report['parameter_count'] = model.parameter_count
        report['config'] = {k: v for k, v in vars(args).items() if k != 'command'}
        (output / 'history.json').write_text(json.dumps(report, indent=2) + '\n')
        print(f'Parameters: {model.parameter_count:,}; best epoch: {report["best_epoch"]}')
        print(f'Checkpoint saved: {output / "model.npz"}')
    else:
        data = load_data(args.path)
        model, mean, scale, majority = load_model(args.model)
        x, y = data[args.split]
        print(json.dumps(metrics(model, (x - mean) / scale, y, majority), indent=2))
