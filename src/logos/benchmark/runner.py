"""Paired benchmark with verified results and opt-in Python allocation profiling."""
import platform
import statistics
import tracemalloc
from collections import defaultdict
from time import perf_counter

from logos.benchmark.cache import CachedPolicy
from logos.logic.semantics import evaluate
from logos.search.mcts import prove_mcts
from logos.search.prover import Status, prove
from logos.verification.certificate import fingerprint
from logos.verification.kernel import verify


def measure(task, mode, policy, seed, simulations, limits, capacity, memory):
    cached = CachedPolicy(policy, capacity) if mode.endswith('-cached') else None
    scorer = cached if cached is not None else policy
    if memory:
        tracemalloc.start()
    start = perf_counter()
    try:
        if 'puct' in mode or mode == 'uct':
            result = prove_mcts(task.goal, task.premises, scorer=scorer,
                                strategy='uct' if mode == 'uct' else 'puct',
                                seed=seed, simulations=simulations, **limits).result
        else:
            result = prove(task.goal, task.premises, scorer=scorer, **limits)
        seconds = perf_counter() - start
        peak = tracemalloc.get_traced_memory()[1] if memory else None
    finally:
        if memory:
            tracemalloc.stop()
    if result.status == Status.PROVED:
        if not task.valid:
            raise RuntimeError('Proof contradicts benchmark semantics')
        verify(result.proof, expected_goal=task.goal, expected_premises=task.premises)
    if result.status == Status.COUNTERMODEL:
        witness = result.countermodel
        if (task.valid or witness is None or not all(evaluate(p, witness) for p in task.premises)
                or evaluate(task.goal, witness)):
            raise RuntimeError('Invalid benchmark countermodel')
    return {'status': result.status.value, 'work': result.states, 'seconds': seconds,
            'lines': len(result.proof.lines) if result.proof else None,
            'proof_sha256': fingerprint(result.proof) if result.proof else None,
            'countermodel': result.countermodel,
            'peak_python_bytes': peak, 'cache': cached.statistics() if cached else None}


def summarize(rows, modes):
    summary = {}
    for mode in modes:
        valid = [r for r in rows if r['valid']]
        invalid = [r for r in rows if not r['valid']]
        runs = [r['results'][mode] for r in rows]
        per_seed = defaultdict(list)
        per_family = defaultdict(list)
        for row in valid:
            solved = row['results'][mode]['status'] == 'PROVED'
            per_seed[row['seed']].append(solved)
            per_family[row['family']].append(solved)
        rates = [statistics.mean(v) for v in per_seed.values()]
        paired = [r for r in valid if r['results'][mode]['status'] == 'PROVED'
                  and r['results']['symbolic']['status'] == 'PROVED']
        deltas = [r['results'][mode]['work'] - r['results']['symbolic']['work'] for r in paired]
        peaks = [v['peak_python_bytes'] for v in runs if v['peak_python_bytes'] is not None]
        summary[mode] = {
            'proved': sum(r['results'][mode]['status'] == 'PROVED' for r in valid),
            'valid_trials': len(valid), 'countermodels': sum(
                r['results'][mode]['status'] == 'COUNTERMODEL' for r in invalid),
            'invalid_trials': len(invalid), 'unknown': sum(v['status'] == 'UNKNOWN' for v in runs),
            'seed_success_mean': statistics.mean(rates) if rates else None,
            'seed_success_sd': statistics.stdev(rates) if len(rates) > 1 else None,
            'family_success': {k: statistics.mean(v) for k, v in per_family.items()},
            'work': sum(v['work'] for v in runs), 'seconds': sum(v['seconds'] for v in runs),
            'mean_proof_lines': statistics.mean(v['lines'] for v in runs if v['lines'] is not None)
            if any(v['lines'] is not None for v in runs) else None,
            'paired_work': {'both_solved': len(deltas), 'lower': sum(d < 0 for d in deltas),
                            'equal': sum(d == 0 for d in deltas),
                            'higher': sum(d > 0 for d in deltas)},
            'cache_hits': sum(v['cache']['hits'] for v in runs if v['cache']),
            'cache_misses': sum(v['cache']['misses'] for v in runs if v['cache']),
            'peak_python_bytes': max(peaks, default=None),
        }
    return summary


def benchmark(tasks, *, ann=None, rl=None, seeds=(42,), simulations=128, capacity=4096,
              memory=False, **limits):
    if not tasks or not 1 <= len(seeds) <= 10 or len(set(seeds)) != len(seeds):
        raise ValueError('Require tasks and one to ten distinct seeds')
    if any(not 0 <= s < 2**32 for s in seeds):
        raise ValueError('Invalid seed')
    if type(capacity) is not int or not 0 <= capacity <= 65536:
        raise ValueError('Invalid cache capacity')
    policies = {'symbolic': None, 'uct': None, 'puct': None}
    for name, policy in (('ann', ann), ('rl', rl)):
        if policy is not None:
            for strategy in ('dfs', 'puct'):
                policies[f'{name}-{strategy}'] = policy
                policies[f'{name}-{strategy}-cached'] = policy
    modes = list(policies)
    rows = []
    for seed in seeds:
        for task in tasks:
            results = {}
            offset = len(rows) % len(modes)
            for mode in modes[offset:] + modes[:offset]:
                results[mode] = measure(task, mode, policies[mode], seed, simulations,
                                        limits, capacity, memory)
            for mode in modes:
                if mode.endswith('-cached'):
                    a, b = results[mode], results[mode[:-7]]
                    keys = ('status', 'work', 'proof_sha256', 'countermodel')
                    if any(a[k] != b[k] for k in keys):
                        raise RuntimeError('Cache changed deterministic search results')
            rows.append({'group': task.group, 'family': task.family, 'valid': task.valid,
                         'seed': seed, 'results': results})
    return {'schema': 'logos-benchmark-report-v1', 'python': platform.python_version(),
            'platform': platform.platform(), 'tasks': len(tasks), 'seeds': list(seeds),
            'simulations': simulations, 'limits': limits, 'memory_profile': memory,
            'cache_capacity': capacity, 'summary': summarize(rows, modes), 'rows': rows}
