"""Evaluate rule ranking on independently audited local deduction states."""

from time import perf_counter

import numpy as np

from logos.datasets.storage import load_audited_dataset
from logos.neural.applicability import applicable_rules
from logos.neural.encoding import LABEL_IDS, LABELS, state_from_example
from logos.neural.mlp import NeuralError


def calibration_error(probabilities, labels, bins=10):
    """Equal-width expected calibration error for the raw top-1 prediction."""
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == labels
    indices = np.minimum((confidence * bins).astype(int), bins - 1)
    return float(sum(
        mask.mean() * abs(confidence[mask].mean() - correct[mask].mean())
        for i in range(bins) if (mask := indices == i).any()
    ))


def per_rule(confusion):
    rows = []
    for i, label in enumerate(LABELS):
        tp = int(confusion[i, i])
        support = int(confusion[i].sum())
        predicted = int(confusion[:, i].sum())
        rows.append({'rule': label, 'support': support, 'predicted': predicted,
                     'precision': tp / predicted if predicted else 0.,
                     'recall': tp / support if support else 0.,
                     'f1': 2 * tp / (support + predicted) if support + predicted else 0.})
    return rows


def report(predictor, path, *, split='test', batch_size=128):
    if split not in ('validation', 'test') or not 1 <= batch_size <= 4096:
        raise NeuralError('Invalid report split or batch size')
    records, _ = load_audited_dataset(path)
    examples = [e for r in records if r['split'] == split for e in r['examples']]
    if not examples:
        raise NeuralError('Empty report split')
    states = [state_from_example(e) for e in examples]
    y = np.array([LABEL_IDS[e['label']] for e in examples])
    start = perf_counter()
    p = np.concatenate([predictor.probabilities(states[i:i + batch_size])
                        for i in range(0, len(states), batch_size)])
    seconds = perf_counter() - start
    ranking = np.argsort(-p, axis=1, kind='stable')
    cm = np.zeros((len(LABELS), len(LABELS)), dtype=int)
    np.add.at(cm, (y, ranking[:, 0]), 1)
    filtered_top1, filtered_top3, label_available, empty, applicable_top1 = 0, 0, 0, 0, 0
    symbolic_first, unique, total_candidates = 0, 0, 0
    start = perf_counter()
    for state, order, target in zip(states, ranking, y):
        candidates = applicable_rules(state)
        allowed = set(candidates)
        unique += len(candidates) == 1
        total_candidates += len(candidates)
        symbolic_first += bool(candidates) and candidates[0] == LABELS[target]
        filtered = [i for i in order if LABELS[i] in allowed]
        label_available += LABELS[target] in allowed
        applicable_top1 += LABELS[order[0]] in allowed
        if not filtered:
            empty += 1
            continue
        filtered_top1 += filtered[0] == target
        filtered_top3 += target in filtered[:3]
    filter_seconds = perf_counter() - start
    n = len(y)
    return {'split': split, 'examples': n, 'accuracy': float(np.mean(ranking[:, 0] == y)),
            'top3_accuracy': float(np.mean(np.any(ranking[:, :3] == y[:, None], axis=1))),
            'majority_accuracy': float(np.mean(y == predictor.majority)),
            'raw_top1_applicable': applicable_top1 / n,
            'filtered_accuracy': float(filtered_top1 / n),
            'filtered_top3_accuracy': filtered_top3 / n,
            'label_availability': label_available / n, 'empty_filtered': empty,
            'symbolic_first_accuracy': symbolic_first / n,
            'unique_applicable_fraction': unique / n,
            'mean_applicable_rules': total_candidates / n,
            'ece_10_bins': calibration_error(p, y), 'per_rule': per_rule(cm),
            'confusion_matrix': cm.tolist(), 'labels': list(LABELS),
            'timing': {'encoding_and_inference_seconds': seconds,
                       'filter_and_ranking_seconds': filter_seconds,
                       'examples_per_second': n / seconds if seconds else None}}
