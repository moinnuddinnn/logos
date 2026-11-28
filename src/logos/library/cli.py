"""Mathlib indexing, retrieval, reranking and checked proving commands."""
import json
from pathlib import Path

from logos.library import index, lean, rank

COMMANDS = {'mathlib-index', 'mathlib-search', 'mathlib-inspect', 'mathlib-prove',
            'mathlib-train', 'mathlib-benchmark'}


def register(commands):
    for name in sorted(COMMANDS):
        p = commands.add_parser(name, help=name.replace('-', ' '))
        if name == 'mathlib-index':
            p.add_argument('--prefix', default='Nat')
            p.add_argument('--limit', type=int, default=5000)
            p.add_argument('--timeout', type=int, default=300)
            p.add_argument('--output', required=True)
            continue
        p.add_argument('--index', required=True)
        if name in {'mathlib-search', 'mathlib-prove'}:
            p.add_argument('query' if name == 'mathlib-search' else 'goal')
            p.add_argument('--top-k', type=int, default=5)
            p.add_argument('--prefix', default='')
            p.add_argument('--ranker')
        if name == 'mathlib-prove':
            p.add_argument('--query')
            p.add_argument('--timeout', type=int, default=120)
            p.add_argument('--output')
        if name == 'mathlib-inspect':
            p.add_argument('name')
        if name in {'mathlib-train', 'mathlib-benchmark'}:
            p.add_argument('labels')
        if name == 'mathlib-train':
            p.add_argument('--epochs', type=int, default=30)
            p.add_argument('--seed', type=int, default=42)
            p.add_argument('--output', required=True)
        if name == 'mathlib-benchmark':
            p.add_argument('--top-k', type=int, default=10)
            p.add_argument('--ranker')


def run(args):
    if args.command == 'mathlib-index':
        idx = lean.extract(args.prefix, args.limit, args.timeout)
        index.save(idx, args.output)
        print(f'Indexed declarations: {len(idx.lemmas)}')
        return 0
    idx = index.load(args.index)
    model_path = getattr(args, 'ranker', None)
    model = rank.Ranker.load(model_path) if model_path else None
    if args.command == 'mathlib-search':
        rows = idx.search(args.query, k=args.top_k, prefix=args.prefix, ranker=model)
        print(json.dumps([{'score': float(score), **vars(lemma)} for score, lemma in rows],
                         indent=2, ensure_ascii=False))
    elif args.command == 'mathlib-inspect':
        if args.name not in idx.by_name:
            raise index.LibraryError('Declaration not in index')
        print(json.dumps(vars(idx.by_name[args.name]), indent=2, ensure_ascii=False))
    elif args.command == 'mathlib-train':
        model = rank.train(idx, rank.labels(args.labels, idx), epochs=args.epochs, seed=args.seed)
        model.save(args.output)
        print(f'Ranker saved: {args.output}')
    elif args.command == 'mathlib-benchmark':
        cases = rank.labels(args.labels, idx)
        report = {'lexical': rank.benchmark(idx, cases, k=args.top_k)}
        if model:
            report['neural'] = rank.benchmark(idx, cases, k=args.top_k, ranker=model)
        print(json.dumps(report, indent=2))
    else:
        report = lean.prove(args.goal, idx, query=args.query, k=args.top_k, prefix=args.prefix,
                            ranker=model, timeout=args.timeout)
        source = report.pop('source')
        if source and args.output:
            with Path(args.output).open('x', encoding='utf-8') as f:
                f.write(source)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report['status'] == 'PROVED' else 3
    return 0
