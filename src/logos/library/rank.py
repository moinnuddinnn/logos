"""Optional NumPy pairwise-feature neural reranker and retrieval evaluation."""
import json
from pathlib import Path

from logos.library.index import LibraryError, read_rows, tokens


def features(query, score, lemma):
    q = set(tokens(query))
    n, s = set(tokens(lemma.name)), set(tokens(lemma.statement))
    size = max(1, len(q))
    return [score / (1 + score), len(q & n) / size, len(q & s) / size,
            len(q & (n | s)) / size, len(q & n) / max(1, len(n)),
            len(q & s) / max(1, len(s))]


def labels(path, index):
    cases = []
    seen = set()
    for row in read_rows(path):
        query, relevant = row.get('query'), row.get('relevant')
        if (not isinstance(query, str) or not query.strip() or len(query) > 4000 or
                query in seen or not isinstance(relevant, list) or not relevant or
                any(not isinstance(n, str) or n not in index.by_name for n in relevant)):
            raise LibraryError('Invalid or duplicate labelled query, or missing lemma')
        seen.add(query)
        cases.append((query, set(relevant)))
    if not cases:
        raise LibraryError('No labelled queries')
    return cases


class Ranker:
    def __init__(self, model):
        self.model = model

    def predict(self, query, rows):
        import numpy as np

        return self.model.predict_proba(np.array([features(query, score, lemma)
                                                  for score, lemma in rows]))[:, 1]

    def save(self, path):
        with Path(path).open('x', encoding='utf-8') as f:
            json.dump({'version': 1, 'widths': self.model.widths,
                       'params': [p.tolist() for p in self.model.params]}, f)

    @classmethod
    def load(cls, path):
        import numpy as np

        from logos.neural.mlp import MLP

        if Path(path).stat().st_size > 100000:
            raise LibraryError('Oversized ranker')
        with Path(path).open(encoding='utf-8') as f:
            data = json.load(f)
        if (not isinstance(data, dict) or data.get('version') != 1 or
                data.get('widths') != [6, 16, 2]):
            raise LibraryError('Unsupported ranker format')
        model = MLP((6, 16, 2))
        params = data.get('params')
        if not isinstance(params, list) or len(params) != len(model.params):
            raise LibraryError('Invalid ranker weights')
        for target, value in zip(model.params, params):
            array = np.asarray(value, dtype=float)
            if array.shape != target.shape or not np.isfinite(array).all():
                raise LibraryError('Invalid ranker weights')
            target[:] = array
        return cls(model)


def train(index, cases, *, epochs=30, seed=42):
    import numpy as np

    from logos.neural.mlp import MLP
    from logos.neural.optim import Optimizer

    if not 1 <= epochs <= 500 or not 0 <= seed < 2**32:
        raise LibraryError('Invalid ranker training configuration')
    x, y = [], []
    for query, relevant in cases:
        negatives = [(score, lemma) for score, lemma in index.search(query, k=100)
                     if lemma.name not in relevant][:10]
        for score, lemma in negatives:
            x.append(features(query, score, lemma))
            y.append(0)
        for name in sorted(relevant):
            lemma = index.by_name[name]
            x.append(features(query, index.score(query, lemma), lemma))
            y.append(1)
    if set(y) != {0, 1}:
        raise LibraryError('Training requires positive and negative pairs')
    x, y = np.asarray(x), np.asarray(y)
    model = MLP((6, 16, 2), seed)
    opt = Optimizer(model.params, lr=.01)
    rng = np.random.default_rng(seed)
    for _ in range(epochs):
        order = rng.permutation(len(y))
        for start in range(0, len(y), 32):
            ids = order[start:start + 32]
            _, grads = model.loss(x[ids], y[ids], gradients=True)
            opt.step(model.params, grads)
    return Ranker(model)


def benchmark(index, cases, *, k=10, ranker=None):
    reciprocal, recall, hits = [], [], []
    for query, relevant in cases:
        names = [lemma.name for _, lemma in index.search(query, k=k, ranker=ranker)]
        ranks = [i + 1 for i, name in enumerate(names) if name in relevant]
        reciprocal.append(1 / min(ranks) if ranks else 0.)
        recall.append(len(ranks) / len(relevant))
        hits.append(bool(ranks))
    count = len(cases)
    return {'queries': count, 'k': k, 'mrr': sum(reciprocal) / count,
            'recall': sum(recall) / count, 'hit_rate': sum(hits) / count}
