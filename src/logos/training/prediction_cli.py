"""Command-line entry points for optional neural prediction tools."""

import json
from dataclasses import asdict

from logos.neural.encoding import State
from logos.parser.parser import parse

COMMANDS = {'predict-rule', 'ann-report'}


def register(commands):
    predict = commands.add_parser('predict-rule', help='Rank immediate local inference rules')
    predict.add_argument('formula')
    predict.add_argument('--premise', action='append', default=[])
    predict.add_argument('--block', nargs=2, action='append', default=[],
                         metavar=('HYPOTHESIS', 'RESULT'))
    predict.add_argument('--scope-depth', type=int, default=0)
    predict.add_argument('--model', required=True)
    predict.add_argument('--top-k', type=int, default=5)
    predict.add_argument('--applicable-only', action='store_true')
    report = commands.add_parser('ann-report', help='Audit and evaluate local rule predictions')
    report.add_argument('path', help='Original verified dataset, not encoded dataset')
    report.add_argument('--model', required=True)
    report.add_argument('--split', choices=['validation', 'test'], default='test')
    report.add_argument('--batch-size', type=int, default=128)


def run(args):
    from logos.neural.prediction import RulePredictor
    from logos.training.prediction_report import report

    predictor = RulePredictor(args.model)
    if args.command == 'predict-rule':
        state = State(parse(args.formula), tuple(parse(p) for p in args.premise),
                      tuple((parse(h), parse(r)) for h, r in args.block), args.scope_depth)
        ranking = predictor.predict(state, top_k=args.top_k, applicable_only=args.applicable_only)
        print(json.dumps({'predictions': [asdict(p) for p in ranking],
                          'applicable_only': args.applicable_only,
                          'probability': 'raw softmax; not calibrated or renormalized'}, indent=2))
    else:
        print(json.dumps(report(predictor, args.path, split=args.split,
                                batch_size=args.batch_size), indent=2))
