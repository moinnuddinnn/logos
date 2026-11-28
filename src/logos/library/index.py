"""Bounded JSONL theorem metadata and lexical premise retrieval."""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


class LibraryError(ValueError):
    """Invalid index, query or library operation."""


NAME = re.compile(r"[A-Za-z][A-Za-z0-9_']*(?:\.[A-Za-z][A-Za-z0-9_']*)*")
MAX_ROWS = 50000
MAX_BYTES = 64 * 1024 * 1024
ALIASES = {'+': 'add', '*': 'mul', '×': 'mul', '≤': 'le', '<': 'lt', '∣': 'dvd',
           '=': 'eq', '^': 'pow', '≠': 'ne', 'addition': 'add', 'multiplication': 'mul',
           'commutative': 'comm', 'commutativity': 'comm', 'associativity': 'assoc',
           'divides': 'dvd', 'divisibility': 'dvd', 'successor': 'succ',
           'reflexivity': 'refl', 'two': '2', 'three': '3'}


def tokens(text):
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    return [ALIASES.get(t, t) for t in re.findall(r'[a-z0-9]+|[+*×≤<∣=^≠]', text.lower())
            if t not in {'forall', 'exists'} and (len(t) > 1 or t in ALIASES or t.isdigit())]


@dataclass(frozen=True)
class Lemma:
    name: str
    statement: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not NAME.fullmatch(self.name):
            raise LibraryError('Unsupported declaration name')
        if not isinstance(self.statement, str) or not 0 < len(self.statement) <= 20000:
            raise LibraryError('Invalid declaration type')


def read_rows(path):
    if Path(path).stat().st_size > MAX_BYTES:
        raise LibraryError('Index exceeds byte limit')
    with Path(path).open(encoding='utf-8') as f:
        rows = []
        for line in f:
            if len(rows) >= MAX_ROWS:
                raise LibraryError('Index exceeds row limit')
            row = json.loads(line)
            if not isinstance(row, dict):
                raise LibraryError('Expected JSON objects')
            rows.append(row)
    return rows


def load(path):
    return Index(Lemma(row.get('name'), row.get('statement')) for row in read_rows(path))


def save(index, path):
    with Path(path).open('x', encoding='utf-8') as f:
        f.writelines(json.dumps(vars(lemma), ensure_ascii=False) + '\n' for lemma in index.lemmas)


class Index:
    def __init__(self, lemmas):
        self.lemmas = tuple(sorted(lemmas, key=lambda x: x.name))
        self.by_name = {x.name: x for x in self.lemmas}
        if not 0 < len(self.lemmas) <= MAX_ROWS or len(self.by_name) != len(self.lemmas):
            raise LibraryError('Empty, oversized or duplicate index')
        self.docs = {x.name: Counter(tokens(x.name) * 3 + tokens(x.statement))
                     for x in self.lemmas}
        df = Counter(t for doc in self.docs.values() for t in doc)
        n = len(self.lemmas)
        self.idf = {t: math.log1p((n - d + .5) / (d + .5)) for t, d in df.items()}
        self.avg = max(1, sum(sum(d.values()) for d in self.docs.values()) / n)

    def score(self, query, lemma):
        doc = self.docs[lemma.name]
        norm = 1.2 * (.25 + .75 * sum(doc.values()) / self.avg)
        score = sum(self.idf.get(t, 0) * doc[t] * 2.2 / (doc[t] + norm)
                    for t in sorted(set(tokens(query))))
        # An explicit declaration-name query takes precedence over lexical similarity.
        return score + (1000 if query.strip() == lemma.name else 0)

    def search(self, query, *, k=10, prefix='', ranker=None):
        if not isinstance(query, str) or not query.strip() or len(query) > 4000:
            raise LibraryError('Query must contain 1–4000 characters')
        if not 1 <= k <= 100 or (prefix and not NAME.fullmatch(prefix)):
            raise LibraryError('Invalid search limit or namespace')
        rows = [(self.score(query, lemma), lemma) for lemma in self.lemmas
                if not prefix or lemma.name.startswith(prefix + '.')]
        rows.sort(key=lambda x: (-x[0], x[1].name))
        if ranker is not None and rows:
            pool = rows[:max(k, 100)]
            scores = ranker.predict(query, pool)
            rows = sorted(zip(scores, (x[1] for x in pool)), key=lambda x: (-x[0], x[1].name))
        return rows[:k]
