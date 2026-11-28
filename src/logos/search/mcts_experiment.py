"""Matched-work comparisons on the original audited theorem dataset."""

from collections import Counter
from time import perf_counter

from logos.datasets.storage import load_audited_dataset
from logos.search.mcts import prove_mcts
from logos.search.prover import Status, prove
from logos.verification.certificate import from_document


def compare_mcts(path, scorer=None, *, split='test', count=100, simulations=256,
                 exploration=1.4, seed=42, **limits):
    if split not in ('validation', 'test') or not 1 <= count <= 5000:
        raise ValueError('Choose validation/test and count between 1 and 5000')
    records, _ = load_audited_dataset(path)
    selected = [r for r in records if r['split'] == split][:count]
    if not selected:
        raise ValueError('Selected split has no problems')
    modes = ['symbolic', 'uct', 'puct']
    if scorer is not None:
        modes += ['neural-dfs', 'neural-puct']
    rows = []
    for i, record in enumerate(selected):
        proof = from_document(record['certificate'])
        row = {'id': record['id'], 'family': record['family']}
        for mode in modes[i % len(modes):] + modes[:i % len(modes)]:
            start = perf_counter()
            trials = None
            if mode in ('symbolic', 'neural-dfs'):
                result = prove(proof.goal, proof.premises,
                               scorer=scorer if mode == 'neural-dfs' else None, **limits)
            else:
                run = prove_mcts(proof.goal, proof.premises,
                                 scorer=scorer if mode == 'neural-puct' else None,
                                 strategy='uct' if mode == 'uct' else 'puct',
                                 simulations=simulations, exploration=exploration,
                                 seed=seed, **limits)
                result, trials = run.result, run.simulations
            elapsed = perf_counter() - start
            if result.status == Status.COUNTERMODEL:
                raise RuntimeError('Countermodel contradicts audited theorem')
            row[mode] = {'status': result.status.value, 'work': result.states,
                         'seconds': elapsed, 'simulations': trials,
                         'lines': len(result.proof.lines) if result.proof else None}
        rows.append(row)
    summary = {}
    for mode in modes:
        values = [row[mode] for row in rows]
        counts = Counter(v['status'] for v in values)
        summary[mode] = {'statuses': dict(counts), 'solved': counts['PROVED'],
                         'success_rate': counts['PROVED'] / len(rows),
                         'work': sum(v['work'] for v in values),
                         'seconds': sum(v['seconds'] for v in values)}
    return {'split': split, 'problems': len(rows), 'limits': limits,
            'simulations': simulations, 'exploration': exploration, 'seed': seed,
            'summary': summary, 'rows': rows}
