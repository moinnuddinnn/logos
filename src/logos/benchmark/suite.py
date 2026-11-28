"""Fresh compositional problems, labelled by semantics, not solver success."""
import itertools
import json
import random
from dataclasses import dataclass
from pathlib import Path

from logos.datasets.generator import problem_key, text
from logos.datasets.storage import load_audited_dataset
from logos.logic.ast import Formula
from logos.logic.semantics import entails
from logos.parser import parse

SCHEMA = 'logos-benchmark-v1'
FAMILIES = ('chain', 'nested_cases', 'composition', 'classical', 'invalid')


@dataclass(frozen=True)
class Task:
    family: str
    goal: Formula
    premises: tuple[Formula, ...]
    valid: bool

    @property
    def group(self):
        return problem_key(self.goal, self.premises, alpha=True)

    def document(self):
        return {'family': self.family, 'goal': text(self.goal),
                'premises': [text(p) for p in self.premises], 'valid': self.valid,
                'group': self.group}


def candidate(rng, family):
    n = rng.randint(2, 5)
    names = [f'B{i}' for i in range(n + 3)]
    rng.shuffle(names)
    a, b, c, *rest = names
    if family == 'chain':
        path = [a, *rest, b]
        premises = [f'{x} -> {y}' for x, y in itertools.pairwise(path)]
        goal = f'{a} -> {b}'
    elif family == 'nested_cases':
        # Nested disjunctions with distinct routes to one conclusion.
        leaves = [a, *rest]
        disj = leaves[0]
        for leaf in leaves[1:]:
            disj = f'({disj} | {leaf})' if rng.randrange(2) else f'({leaf} | {disj})'
        premises = [disj, *(f'{x} -> {b}' for x in leaves)]
        goal = b
    elif family == 'composition':
        premises = [f'{a} -> ({b} & {c})', f'{b} -> {rest[0]}',
                    f'{c} -> {rest[1]}']
        left, right = rest[:2]
        for name in rest[2:]:
            premises.append(f'{left} -> {name}')
            left = name
        goal = f'{a} -> ({left} & {right})' if rng.randrange(2) else f'{a} -> ({right} & {left})'
    elif family == 'classical':
        # Vary the connective structure, not only the atom names.
        expr = a
        for name in rest:
            expr = f'({expr} {rng.choice(("&", "|", "->"))} {name})'
        premises = []
        goal = f'(({expr} -> {b}) -> {expr}) -> {expr}'
    else:
        path = [a, *rest, b]
        premises = [path[0], *(f'{x} -> {y}' for x, y in itertools.pairwise(path))]
        goal = c
    rng.shuffle(premises)
    g, ps = parse(goal), tuple(map(parse, premises))
    return Task(family, g, ps, entails(ps, g).valid)


def generate_suite(count=50, seed=2026, exclude=None):
    if not 1 <= count <= 500 or not 0 <= seed < 2**32:
        raise ValueError('Invalid count or seed')
    excluded = set()
    if exclude is not None:
        records, _ = load_audited_dataset(exclude)
        excluded = {r['group'] for r in records}
    rng = random.Random(seed)
    tasks = []
    seen = set(excluded)
    for _ in range(count * 500):
        task = candidate(rng, FAMILIES[len(tasks) % len(FAMILIES)])
        if task.group in seen:
            continue
        seen.add(task.group)
        tasks.append(task)
        if len(tasks) == count:
            return {'schema': SCHEMA, 'seed': seed, 'excluded_groups': len(excluded),
                    'tasks': [t.document() for t in tasks]}
    raise ValueError('Not enough unique benchmark tasks for this configuration')


def load_suite(path):
    doc = json.loads(Path(path).read_text())
    if doc['schema'] != SCHEMA or not 1 <= len(doc['tasks']) <= 500:
        raise ValueError('Invalid benchmark schema or size')
    tasks, seen = [], set()
    for row in doc['tasks']:
        task = Task(row['family'], parse(row['goal']), tuple(map(parse, row['premises'])),
                    row['valid'])
        if (task.family not in FAMILIES or type(task.valid) is not bool
                or task.valid != entails(task.premises, task.goal).valid
                or task.group != row['group'] or task.group in seen):
            raise ValueError('Invalid benchmark task or duplicate structural group')
        seen.add(task.group)
        tasks.append(task)
    return tasks
