"""Extract theorem metadata and check restricted natural-number goals in Mathlib."""
import json
import re
import tempfile
import time
from pathlib import Path

from logos.lean.bridge import invoke
from logos.lean.translate import OPS, LeanError
from logos.library.index import NAME, Index, Lemma, LibraryError
from logos.logic import first_order as fo
from logos.parser.first_order import parse_formula

HEADER = (
    'import Mathlib\n'
    'set_option linter.unreachableTactic false\n'
    'set_option linter.unusedTactic false\n'
    'set_option warningAsError true\n'
    'set_option linter.unusedVariables false\n'
)
STANDARD_AXIOMS = {'propext', 'Classical.choice', 'Quot.sound'}


TARGETED_NAMES = {
    'Nat.add_comm',
    'Nat.prime_two',
}

TARGETED_SYMBOLS = {
    'Nat.zero',
    'Nat.succ',
    'Nat.add',
    'Nat.mul',
    'Nat.Prime',
}


def mathlib_import(names=()):
    """Use a narrow module only for known declarations."""
    if names and set(names) <= TARGETED_NAMES:
        return 'import Mathlib.Data.Nat.Prime.Basic\nimport Lean\n'

    return 'import Mathlib\n'


def proof_import(statement, name):
    """Keep full-library access for unsupported goal symbols."""
    symbols = set(re.findall(
        r'\b[A-Za-z_][A-Za-z_0-9]*\.[A-Za-z_][A-Za-z_0-9]*',
        statement
    ))

    if symbols <= TARGETED_SYMBOLS:
        return mathlib_import((name,))

    return mathlib_import()


def run_source(source, timeout=60):
    with tempfile.TemporaryDirectory(prefix='logos-mathlib-') as folder:
        path = Path(folder) / 'Library.lean'
        path.write_text(source, encoding='utf-8')
        return invoke(['lake', 'env', 'lean', str(path)], timeout)


def extraction_source(prefix, limit, *, names=()):
    if not NAME.fullmatch(prefix) or not 1 <= limit <= 50000:
        raise LibraryError('Invalid namespace or extraction limit')
    condition = f'name.startsWith "{prefix}."'
    if names:
        if any(
            not NAME.fullmatch(name) or not name.startswith(prefix + '.')
            for name in names
        ):
            raise LibraryError('Invalid targeted declaration name')
        matches = ' || '.join(f'name == "{name}"' for name in names)
        condition += f' && ({matches})'
    return f'''{mathlib_import(names)}open Lean Elab Command
set_option maxHeartbeats 0
run_cmd liftTermElabM do
  let env ← getEnv
  let mut count := 0
  for (n, info) in env.constants.toList do
    if count >= {limit} then break
    let name := n.toString
    if {condition} then
      if let .thmInfo thm := info then
        let fmt ← Meta.ppExpr thm.type
        let row := Json.mkObj [("name", toJson name), ("statement", toJson fmt.pretty)]
        let _ ← liftM (IO.println ("LOGOS_ROW " ++ row.compress))
        count := count + 1
'''


def extract(prefix='Nat', limit=5000, timeout=300, *, names=()):
    output = run_source(extraction_source(prefix, limit, names=names), timeout)
    rows = []
    for line in output.splitlines():
        if line.startswith('LOGOS_ROW '):
            row = json.loads(line[10:])
            if NAME.fullmatch(row['name']) and len(row['statement']) <= 20000:
                rows.append(Lemma(row['name'], row['statement']))
    if len(rows) > limit:
        raise LibraryError('Extractor exceeded requested limit')
    return Index(rows)


FUNCTIONS = {'zero': ('Nat.zero', 0), 'succ': ('Nat.succ', 1), 'add': ('Nat.add', 2),
             'mul': ('Nat.mul', 2), 'sub': ('Nat.sub', 2), 'div': ('Nat.div', 2),
             'mod': ('Nat.mod', 2), 'pow': ('Nat.pow', 2), 'gcd': ('Nat.gcd', 2),
             'factorial': ('Nat.factorial', 1)}
PREDICATES = {'Prime': ('Nat.Prime', 1), 'Coprime': ('Nat.Coprime', 2),
              'Le': ('LE.le', 2), 'Lt': ('LT.lt', 2), 'Dvd': ('Dvd.dvd', 2)}


def goal_source(text):
    """Only closed first-order Nat formulas; user strings are never spliced as Lean code."""
    formula = parse_formula(text)
    if fo.free_variables(formula):
        raise LibraryError('Library goals must be closed; bind variables explicitly')

    def app(mapping, name, args, bound):
        if name not in mapping or mapping[name][1] != len(args):
            raise LibraryError(f'Unsupported natural-number symbol: {name}')
        target = mapping[name][0]
        if not args:
            return target
        return '(' + ' '.join((target, *(term(t, bound) for t in args))) + ')'

    def term(t, bound):
        if isinstance(t, fo.Var):
            return bound[t.name]
        return app(FUNCTIONS, t.name, t.args, bound)

    def render(f, bound):
        if isinstance(f, fo.Eq):
            return f'({term(f.left, bound)} = {term(f.right, bound)})'
        if isinstance(f, fo.Pred):
            return app(PREDICATES, f.name, f.args, bound)
        if isinstance(f, fo.Truth):
            return 'True' if f.value else 'False'
        if isinstance(f, fo.Neg):
            return f'(¬ {render(f.operand, bound)})'
        if isinstance(f, fo.Conn):
            return f'({render(f.left, bound)} {OPS[f.op]} {render(f.right, bound)})'
        name = f'x{len(bound)}'
        # Shadowed binders still need distinct Lean names.
        while name in bound.values():
            name += 'x'
        quant = '∀' if f.kind == fo.Quantifier.FORALL else '∃'
        body = render(f.body, {**bound, f.variable.name: name})
        return f'({quant} {name} : Nat, {body})'

    return render(formula, {})


def proof_source(goal, name):
    if not NAME.fullmatch(name):
        raise LibraryError('Invalid lemma name')
    statement = goal_source(goal)
    lemma = '_root_.' + name
    header = HEADER.replace(
        'import Mathlib\n',
        proof_import(statement, name),
        1
    )
    return header + f'''theorem logos_library : {statement} := by
  first
  | exact {lemma}
  | intros; exact {lemma}
  | intros; apply {lemma} <;> assumption
#print axioms logos_library
'''


def audit_axioms(output):
    if re.search(r"'logos_library' does not depend on any axioms", output):
        return []
    match = re.search(r"'logos_library' depends on axioms: \[([^\]]*)\]", output)
    if not match:
        raise LibraryError('Missing Lean axiom audit')
    axioms = [x.strip() for x in match[1].split(',') if x.strip()]
    if set(axioms) - STANDARD_AXIOMS:
        raise LibraryError('Unexpected axiom dependency: ' + ', '.join(axioms))
    return axioms


def prove(goal, index, *, query=None, k=5, prefix='', ranker=None, timeout=120):
    statement = goal_source(goal)
    if not 1 <= timeout <= 300:
        raise LibraryError('Invalid total timeout')
    started = time.monotonic()
    # Check each required import scope before attempting its proofs.
    checked_imports = set()
    attempts = []
    for score, lemma in index.search(query or statement, k=k, prefix=prefix, ranker=ranker):
        imports = proof_import(statement, lemma.name)

        if imports not in checked_imports:
            remaining = int(timeout - (time.monotonic() - started))

            if remaining < 1:
                break

            run_source(imports, remaining)
            checked_imports.add(imports)

        remaining = int(timeout - (time.monotonic() - started))
        if remaining < 1:
            break
        source = proof_source(goal, lemma.name)
        try:
            output = run_source(source, remaining)
            axioms = audit_axioms(output)
        except (LeanError, LibraryError) as exc:
            attempts.append({'name': lemma.name, 'error': str(exc)[:1000]})
            continue
        return {'status': 'PROVED', 'lemma': lemma.name, 'score': float(score),
                'axioms': axioms, 'attempts': attempts, 'source': source}
    return {'status': 'UNKNOWN', 'attempts': attempts, 'source': None}
