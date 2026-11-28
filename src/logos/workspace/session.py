"""Stateful terminal interface. All automated proofs use the existing CLI backends."""

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from logos.logic.ast import format_formula
from logos.parser import parse
from logos.parser.first_order import parse_formula
from logos.proof.deduction import Deduction, Subproof
from logos.verification.certificate import dumps
from logos.verification.kernel import MAX_LINES, verify

MODES = ('prop', 'fol', 'pa', 'recursive', 'mathlib')
STRATEGIES = ('symbolic', 'ann', 'uct', 'puct', 'ann-puct', 'rl-dfs', 'rl-puct')
TOOLS = frozenset({
    'rules', 'evaluate', 'truth-table', 'entails', 'equivalent', 'normalize', 'fol-parse',
    'fol-unify', 'pa-axioms', 'pa-normalize', 'lean-info', 'lean-export', 'mathlib-index',
    'mathlib-inspect', 'mathlib-benchmark', 'benchmark-generate', 'benchmark-run',
    'ann-report', 'rl-evaluate', 'dataset-check',
})
HELP = '''LOGOS | interactive theorem workspace
  new MODE             prop / fol / pa / recursive / mathlib (clears current problem)
  goal FORMULA         set a mathematical conclusion
  premise FORMULA      append a premise; prop and fol only
  drop N               remove a premise by its displayed number
  show                 display current problem, strategy and manual proof
  strategy NAME        symbolic / ann / uct / puct / ann-puct / rl-dfs / rl-puct
  set KEY VALUE        ann, rl, index, ranker, query, depth, work, simulations, seed, top
  prove [PATH]         search; optionally save a new certificate (Mathlib: Lean source)
  predict [FORMULA]    rank immediate rules for goal or local target
  manual               begin a propositional natural deduction
  assume FORMULA       open a subproof
  derive RULE [--refs N ...] [--blocks N ...] [--goal "FORMULA"]
  close                close current assumption scope
  finish [PATH]        independently check manual proof; optionally save certificate
  abort                discard manual proof, retain problem
  verify PATH          verify certificate against current goal and premises
  lean PATH            externally verify certificate of current logic kind
  search QUERY         retrieve Mathlib lemmas (not proofs)
  report PATH          summarize existing scientific benchmark JSON
  tools COMMAND ...    run supported additional LOGOS commands; quote formulas/paths
  help / quit          display this help / exit
Formulas after goal, premise, assume and search need no surrounding quotes.
Paths with spaces must be quoted. Use a new output filename for each proof.
'''


def invoke(args):
    """Call the public CLI without a shell. Recover from argparse/backend errors."""
    from logos.cli import main

    try:
        return main(args) or 0
    except SystemExit as exc:
        return int(exc.code or 0)


def one(text, label):
    values = shlex.split(text)
    if len(values) != 1:
        raise ValueError(f'Expected one {label}')
    return values[0]


def destination(text):
    if not text:
        return None
    path = Path(one(text, 'output path')).expanduser()
    if path.exists() or path.is_symlink():
        raise ValueError('Output already exists; choose a new filename')
    if not path.parent.is_dir():
        raise ValueError('Output parent directory does not exist')
    return str(path)


def flags(name, values):
    return [part for value in values for part in (name, value)]


def benchmark_report(path):
    with Path(path).open('rb') as stream:
        data = stream.read(16_000_001)
    if len(data) > 16_000_000:
        raise ValueError('Report exceeds 16 MB limit')
    report = json.loads(data)
    summary = report.get('summary') if isinstance(report, dict) else None
    if not isinstance(summary, dict) or not summary:
        raise ValueError('Expected a nonempty benchmark summary')
    rows = []
    for name, row in summary.items():
        if not isinstance(row, dict):
            raise ValueError('Invalid benchmark row')  # noqa: TRY004
        proved, total, work, seconds = (row.get(k) for k in
                                        ('proved', 'valid_trials', 'work', 'seconds'))
        if (type(proved) is not int or type(total) is not int or not 0 <= proved <= total
                or type(work) is not int or work < 0 or type(seconds) not in (float, int)
                or not 0 <= seconds < float('inf')):
            raise ValueError('Invalid benchmark metrics')
        rate = f'{proved / total:.1%}' if total else 'n/a'
        rows.append(f'{name:<22} {proved:>4}/{total:<4} {rate:>8} {work:>10} {seconds:>10.4f}')
    print(f'{"Strategy":<22} {"Proved":>9} {"Rate":>8} {"Work":>10} {"Seconds":>10}')
    print('\n'.join(rows))
    print('Imported report; not a fresh verification of its results.')


@dataclass
class Session:
    mode: str = 'prop'
    goal: str = ''
    premises: list[str] = field(default_factory=list)
    strategy: str = 'symbolic'
    options: dict = field(default_factory=lambda: {
        'ann': 'runs/ann-v1/model.npz', 'rl': 'runs/rl-v1/model.npz',
        'index': 'runs/mathlib/nat.jsonl', 'ranker': '', 'query': '',
        'depth': 8, 'work': 10000, 'simulations': 128, 'seed': 42, 'top': 5,
    })
    deduction: Deduction | None = None
    closed: list[Subproof] = field(default_factory=list)

    def require_goal(self):
        if not self.goal:
            raise ValueError('Set a goal first')

    def editable(self):
        if self.deduction is not None:
            raise ValueError('Finish or abort the manual proof before changing the problem')

    def formula(self, text):
        if not text:
            raise ValueError('Expected a formula')
        parser = parse if self.mode == 'prop' else parse_formula
        parser(text)
        return text

    def settings(self, text):
        key, _, value = text.partition(' ')
        if key not in self.options or not value.strip():
            raise ValueError('Expected set KEY VALUE; see help')
        value = value.strip()
        bounds = {'depth': (0, 16), 'work': (1, 200000), 'simulations': (1, 10000),
                  'seed': (0, 2**32 - 1), 'top': (1, 50)}
        if key in bounds:
            number = int(value)
            low, high = bounds[key]
            if not low <= number <= high:
                raise ValueError(f'{key} must be between {low} and {high}')
            self.options[key] = number
        else:
            self.options[key] = '' if value == '-' else one(value, 'value')

    def show(self):
        print(f'Mode: {self.mode}; strategy: {self.strategy if self.mode == "prop" else "n/a"}')
        print(f'Goal: {self.goal or "(not set)"}')
        print('Premises:')
        for i, premise in enumerate(self.premises, 1):
            print(f'  {i}. {premise}')
        if not self.premises:
            print('  (none)')
        print('Settings: ' + json.dumps(self.options, ensure_ascii=False))
        if self.deduction is not None:
            for line in self.deduction.lines:
                print(f'{line.number:>3}. {"| " * len(line.scope)}'
                      f'{format_formula(line.formula)} [{line.rule}] '
                      f'refs={line.refs} blocks={line.blocks}')
            ids = [b.assumption.number for b in self.closed]
            print(f'Open scope: {self.deduction.scope}; closed block IDs: {ids}')

    def library_flags(self):
        o = self.options
        result = ['--index', o['index'], '--top-k', str(o['top'])]
        if o['ranker']:
            result += ['--ranker', o['ranker']]
        return result

    def proof_args(self, output=None):
        self.require_goal()
        o = self.options
        args = []
        if self.mode == 'prop':
            strategy = self.strategy
            command = ('rl-prove' if strategy.startswith('rl-') else 'mcts-prove'
                       if strategy in ('uct', 'puct', 'ann-puct') else 'prove')
            args = [command, self.goal, *flags('--premise', self.premises),
                    '--max-depth', str(o['depth']), '--max-states', str(o['work'])]
            if strategy in ('ann', 'ann-puct'):
                args += ['--model', o['ann']]
            if strategy.startswith('rl-'):
                args += ['--model', o['rl'], '--strategy', strategy[3:]]
            if command == 'mcts-prove':
                args += ['--strategy', 'uct' if strategy == 'uct' else 'puct']
            if command in ('mcts-prove', 'rl-prove'):
                args += ['--simulations', str(o['simulations']), '--seed', str(o['seed'])]
        elif self.mode == 'fol':
            args = ['fol-prove', self.goal, *flags('--premise', self.premises),
                    '--max-depth', str(o['depth']), '--max-work', str(o['work'])]
        elif self.mode in ('pa', 'recursive'):
            args = ['pa-prove', self.goal, '--theory', self.mode, '--max-work', str(o['work']),
                    '--show-proof']
        else:
            args = ['mathlib-prove', self.goal, *self.library_flags()]
            if o['query']:
                args += ['--query', o['query']]
        if output:
            args += ['--output' if self.mode == 'mathlib' else '--certificate', output]
        return args

    def verify_args(self, path):
        self.require_goal()
        if self.mode == 'mathlib':
            raise ValueError('Mathlib produces Lean source, not a LOGOS certificate')
        if self.mode in ('pa', 'recursive'):
            return ['pa-verify', path, '--theory', self.mode, '--goal', self.goal]
        return ['verify' if self.mode == 'prop' else 'fol-verify', path, '--goal', self.goal,
                *(flags('--premise', self.premises) if self.premises else ['--theorem'])]

    def manual(self, command, text):
        if command == 'manual':
            self.editable()
            self.require_goal()
            if self.mode != 'prop':
                raise ValueError('Manual deduction is propositional only')
            self.deduction = Deduction(map(parse, self.premises))
            self.closed.clear()
            print('Manual proof started; use assume, derive, close, finish.')
            return
        d = self.deduction
        if d is None:
            raise ValueError('Start a manual proof first')
        if command in ('assume', 'derive') and len(d.lines) >= MAX_LINES:
            raise ValueError('Manual proof line limit reached')
        if command == 'abort':
            self.deduction = None
            self.closed.clear()
            print('Manual proof discarded')
        elif command == 'assume':
            line = d.assume(parse(text))
            print(f'{line.number}. {format_formula(line.formula)} [assume]')
        elif command == 'close':
            block = d.close()
            self.closed.append(block)
            print(f'Closed block {block.assumption.number}')
        elif command == 'derive':
            import argparse

            p = argparse.ArgumentParser(prog='derive')
            p.add_argument('rule')
            p.add_argument('--refs', type=int, nargs='+', default=[])
            p.add_argument('--blocks', type=int, nargs='+', default=[])
            p.add_argument('--goal')
            try:
                opts = p.parse_args(shlex.split(text))
            except SystemExit as exc:
                if exc.code:
                    raise ValueError('Invalid derive arguments') from exc
                return
            line = d.derive(opts.rule, opts.refs, blocks=opts.blocks,
                            conclusion=parse(opts.goal) if opts.goal else None)
            print(f'{line.number}. {format_formula(line.formula)} [{line.rule}]')
        else:
            proof = d.finish(parse(self.goal))
            verify(proof, expected_goal=parse(self.goal),
                   expected_premises=tuple(map(parse, self.premises)))
            path = destination(text)
            if path:
                data = dumps(proof)
                with Path(path).open('x', encoding='utf-8') as stream:
                    stream.write(data)
            print('Independently verified: True')
            if path:
                print(f'Certificate saved: {path}')
            self.deduction = None
            self.closed.clear()

    def execute(self, line):
        """Return 0, a backend error/status code, or None to quit."""
        command, _, text = line.strip().partition(' ')
        text = text.strip()
        if not command or command.startswith('#'):
            return 0
        if command == 'quit':
            return None
        if command == 'help':
            print(HELP)
        elif command == 'new':
            self.editable()
            if text not in MODES:
                raise ValueError('Unknown logic mode')
            self.mode, self.goal, self.premises = text, '', []
            self.strategy = 'symbolic'
        elif command == 'goal':
            self.editable()
            self.goal = self.formula(text)
        elif command == 'premise':
            self.editable()
            if self.mode not in ('prop', 'fol'):
                raise ValueError('This mode uses theory axioms, not arbitrary premises')
            if len(self.premises) >= MAX_LINES:
                raise ValueError('Premise limit reached')
            self.premises.append(self.formula(text))
        elif command == 'drop':
            self.editable()
            i = int(text)
            if not 1 <= i <= len(self.premises):
                raise ValueError('Unknown premise number')
            del self.premises[i - 1]
        elif command == 'show':
            self.show()
        elif command == 'strategy':
            if self.mode != 'prop' or text not in STRATEGIES:
                raise ValueError('Unknown or unsupported propositional strategy')
            self.strategy = text
        elif command == 'set':
            self.settings(text)
        elif command == 'prove':
            self.editable()
            return invoke(self.proof_args(destination(text)))
        elif command == 'predict':
            if self.mode != 'prop':
                raise ValueError('Neural rule prediction is propositional only')
            target = self.formula(text or self.goal)
            context = self.premises
            blocks = []
            depth = 0
            if self.deduction is not None:
                scope = self.deduction.scope
                depth = len(scope)
                context = [format_formula(item.formula, ascii=True)
                           for item in self.deduction.lines
                           if scope[:len(item.scope)] == item.scope]
                for block in self.closed:
                    if block.assumption.scope[:-1] == scope:
                        blocks.extend(['--block', format_formula(block.assumption.formula,
                                                                ascii=True),
                                       format_formula(block.conclusion.formula, ascii=True)])
            return invoke(['predict-rule', target, *flags('--premise', context), *blocks,
                           '--scope-depth', str(depth), '--model', self.options['ann'],
                           '--top-k', str(min(17, self.options['top']))])
        elif command in ('manual', 'abort', 'assume', 'close', 'derive', 'finish'):
            self.manual(command, text)
        elif command == 'verify':
            return invoke(self.verify_args(one(text, 'certificate path')))
        elif command == 'lean':
            if self.mode == 'mathlib':
                raise ValueError('Use lake env lean on exported Mathlib source')
            path = one(text, 'certificate path')
            result = invoke(self.verify_args(path))
            return result or invoke(['lean-verify', path, '--kind', self.mode])
        elif command == 'search':
            if not text:
                raise ValueError('Expected search query')
            return invoke(['mathlib-search', text, *self.library_flags()])
        elif command == 'report':
            benchmark_report(one(text, 'report path'))
        elif command == 'tools':
            args = shlex.split(text)
            if not args or args[0] not in TOOLS:
                raise ValueError('Unsupported tool command')
            return invoke(args)
        else:
            raise ValueError('Unknown workspace command; type help')
        return 0
