"""Paired matched-budget evaluation on an audited theorem dataset."""

from collections import Counter
from time import perf_counter

from logos.datasets.storage import load_audited_dataset
from logos.search.prover import Status, prove
from logos.verification.certificate import from_document


def compare(path, scorer, *, split='test', count=100, **limits):
    if split not in ('validation', 'test') or type(count) is not int or not 1 <= count <= 5000:
        raise ValueError('Choose validation/test and a count between 1 and 5000')
    records, _ = load_audited_dataset(path)
    selected = [r for r in records if r['split'] == split][:count]
    if not selected:
        raise ValueError('Selected split has no problems')
    rows = []
    for i, record in enumerate(selected):
        proof = from_document(record['certificate'])
        row = {'id': record['id'], 'family': record['family']}
        # Alternate order to reduce systematic warm-cache bias.
        modes = [('symbolic', None), ('neural', scorer)]
        if i % 2:
            modes.reverse()
        for name, policy in modes:
            start = perf_counter()
            result = prove(proof.goal, proof.premises, scorer=policy, **limits)
            row[name] = {'status': result.status.value, 'work': result.states,
                         'seconds': perf_counter() - start,
                         'lines': len(result.proof.lines) if result.proof is not None else None}
            if result.status == Status.COUNTERMODEL:
                raise RuntimeError('Countermodel contradicts audited theorem')
        rows.append(row)
    summary = {}
    for mode in ('symbolic', 'neural'):
        values = [r[mode] for r in rows]
        counts = Counter(v['status'] for v in values)
        summary[mode] = {'statuses': dict(counts), 'solved': counts['PROVED'],
                         'success_rate': counts['PROVED'] / len(rows),
                         'work': sum(v['work'] for v in values),
                         'seconds': sum(v['seconds'] for v in values)}
    both = [r for r in rows if r['symbolic']['status'] == r['neural']['status'] == 'PROVED']
    summary['paired'] = {'both_proved': len(both),
                         'neural_only': sum(r['neural']['status'] == 'PROVED' and
                                            r['symbolic']['status'] != 'PROVED' for r in rows),
                         'symbolic_only': sum(r['symbolic']['status'] == 'PROVED' and
                                              r['neural']['status'] != 'PROVED' for r in rows),
                         'neural_less_work': sum(r['neural']['work'] < r['symbolic']['work'] for r in both),
                         'symbolic_less_work': sum(r['neural']['work'] > r['symbolic']['work'] for r in both),
                         'equal_work': sum(r['neural']['work'] == r['symbolic']['work'] for r in both)}
    return {'split': split, 'problems': len(rows), 'limits': limits,
            'summary': summary, 'rows': rows}
