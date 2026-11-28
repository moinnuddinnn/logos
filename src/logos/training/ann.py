"""Load encoded splits, train on train, select on validation, evaluate separately."""

import hashlib
import json
from pathlib import Path

import numpy as np

from logos.neural.encoding import FEATURE_NAMES, LABELS, SCHEMA, TOKENS
from logos.neural.mlp import MLP, NeuralError
from logos.neural.optim import Optimizer

WIDTH = len(FEATURE_NAMES)
CLASSES = len(LABELS)
DEFAULT_HIDDEN = (256, 128, 64)
MODEL_SCHEMA = 'logos-ann-v1'


def load_data(path):
    path = Path(path)
    try:
        manifest = json.loads((path / 'manifest.json').read_text())
        if (manifest['schema'] != SCHEMA or manifest['feature_names'] != list(FEATURE_NAMES)
                or manifest['labels'] != list(LABELS) or manifest['tokens'] != list(TOKENS)):
            raise NeuralError('Incompatible encoding schema')
        datasets, groups, ids = {}, {}, {}
        for split in ('train', 'validation', 'test'):
            raw = (path / f'{split}.jsonl').read_bytes()
            stats = manifest['splits'][split]
            if hashlib.sha256(raw).hexdigest() != stats['sha256']:
                raise NeuralError(f'{split}: checksum mismatch')
            features, labels = [], []
            seen = set()
            for line in raw.splitlines():
                row = json.loads(line)
                x, y = row['features'], row['label']
                if (not isinstance(x, list) or len(x) != WIDTH or
                        any(type(v) is not int or not 0 <= v <= 65536 for v in x) or
                        type(y) is not int or not 0 <= y < CLASSES):
                    raise NeuralError('Invalid encoded feature or label')
                group, problem = row['group'], row['problem_id']
                key = (problem, row['line'])
                if (groups.setdefault(group, split) != split or
                        ids.setdefault(problem, split) != split or key in seen):
                    raise NeuralError('Duplicate row or cross-split leakage')
                seen.add(key)
                features.append(x)
                labels.append(y)
            if len(labels) != stats['examples'] or not labels:
                raise NeuralError(f'{split}: empty split or count mismatch')
            y = np.asarray(labels, dtype=np.int64)
            if np.bincount(y, minlength=CLASSES).tolist() != stats['label_counts']:
                raise NeuralError(f'{split}: label counts mismatch')
            datasets[split] = (np.asarray(features, dtype=np.float64), y)
        return datasets
    except (KeyError, TypeError, OSError, ValueError, OverflowError) as exc:
        if isinstance(exc, NeuralError):
            raise
        raise NeuralError(f'Invalid encoded dataset: {exc}') from exc


def metrics(model, x, y, majority):
    p = model.predict_proba(x)
    ranking = np.argsort(-p, axis=1, kind='stable')
    predicted = ranking[:, 0]
    cm = np.zeros((CLASSES, CLASSES), dtype=np.int64)
    np.add.at(cm, (y, predicted), 1)
    denominator = cm.sum(axis=0) + cm.sum(axis=1)
    f1 = np.divide(2 * cm.diagonal(), denominator, out=np.zeros(CLASSES), where=denominator != 0)
    return {'loss': model.loss(x, y), 'accuracy': float(np.mean(predicted == y)),
            'top3_accuracy': float(np.mean(np.any(ranking[:, :3] == y[:, None], axis=1))),
            'macro_f1': float(f1.mean()), 'majority_accuracy': float(np.mean(y == majority)),
            'examples': len(y), 'confusion_matrix': cm.tolist(), 'labels': list(LABELS)}


def fit(data, *, hidden=DEFAULT_HIDDEN, epochs=30, batch_size=32, lr=.001,
        optimizer='adam', seed=42, progress=None):
    if not 1 <= epochs <= 1000 or not 1 <= batch_size <= 4096:
        raise NeuralError('Invalid epoch or batch size')
    x, y = data['train']
    vx, vy = data['validation']
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-8] = 1.
    x, vx = (x - mean) / scale, (vx - mean) / scale
    majority = int(np.bincount(y, minlength=CLASSES).argmax())
    model = MLP((WIDTH, *hidden, CLASSES), seed)
    opt = Optimizer(model.params, name=optimizer, lr=lr)
    rng = np.random.default_rng(seed)
    best_loss, best, best_epoch = float('inf'), None, 0
    history = []
    for epoch in range(1, epochs + 1):
        indices = rng.permutation(len(y))
        for start in range(0, len(y), batch_size):
            ix = indices[start:start + batch_size]
            _, grads = model.loss(x[ix], y[ix], gradients=True)
            opt.step(model.params, grads)
        val = metrics(model, vx, vy, majority)
        row = {'epoch': epoch, 'train_loss': model.loss(x, y),
               'validation_loss': val['loss'], 'validation_accuracy': val['accuracy']}
        history.append(row)
        if val['loss'] < best_loss:
            best_loss, best_epoch = val['loss'], epoch
            best = [p.copy() for p in model.params]
        if progress:
            progress(row)
    model.params = best
    return model, mean, scale, majority, {'best_epoch': best_epoch, 'history': history,
                                          'validation': metrics(model, vx, vy, majority)}


def save_model(path, model, mean, scale, majority):
    metadata = {'schema': MODEL_SCHEMA, 'widths': model.widths, 'majority': majority,
                'features': list(FEATURE_NAMES), 'labels': list(LABELS)}
    with Path(path).open('xb') as stream:
        np.savez_compressed(stream, metadata=json.dumps(metadata), mean=mean, scale=scale,
                            **{f'p{i}': p for i, p in enumerate(model.params)})


def load_model(path):
    try:
        with np.load(path, allow_pickle=False) as archive:
            meta = json.loads(archive['metadata'].item())
            if (meta['schema'] != MODEL_SCHEMA or meta['features'] != list(FEATURE_NAMES)
                    or meta['labels'] != list(LABELS) or meta['widths'][0] != WIDTH
                    or meta['widths'][-1] != CLASSES or type(meta['majority']) is not int
                    or not 0 <= meta['majority'] < CLASSES):
                raise NeuralError('Incompatible checkpoint schema')
            model = MLP(meta['widths'])
            for i, expected in enumerate(model.params):
                p = archive[f'p{i}']
                if p.shape != expected.shape or p.dtype.kind != 'f' or not np.isfinite(p).all():
                    raise NeuralError('Invalid checkpoint parameter')
                model.params[i] = p.astype(np.float64)
            mean, scale = archive['mean'], archive['scale']
            if (mean.shape != (WIDTH,) or scale.shape != (WIDTH,) or
                    not np.isfinite(mean).all() or not np.isfinite(scale).all() or np.any(scale <= 0)):
                raise NeuralError('Invalid checkpoint normalization')
            return model, mean, scale, meta['majority']
    except (KeyError, TypeError, OSError, ValueError, IndexError) as exc:
        if isinstance(exc, NeuralError):
            raise
        raise NeuralError(f'Invalid checkpoint: {exc}') from exc
