"""Translate checked LOGOS derivations into explicit Lean 4 proof terms."""
from logos.arithmetic.theory import AXIOMS, is_induction, validate_formula, validate_premises
from logos.logic import ast
from logos.logic import first_order as fo
from logos.verification import fol_kernel, kernel


class LeanError(ValueError):
    """Unsupported translation or Lean verification failure."""


HEADER = ('import Lean\n\nset_option linter.unusedVariables false\n'
          'set_option warningAsError true\n\n')
OPS = {ast.BinaryOp.AND: '∧', ast.BinaryOp.OR: '∨',
       ast.BinaryOp.IMPLIES: '→', ast.BinaryOp.IFF: '↔'}


def application(name, *args):
    return '(' + ' '.join((name, *args)) + ')' if args else name


def logical_term(rule, args):
    names = {'and_intro': 'And.intro', 'and_left': 'And.left', 'and_right': 'And.right',
             'or_left': 'Or.inl', 'or_right': 'Or.inr', 'or_elim': 'Or.elim',
             'false_elim': 'False.elim', 'dne': 'Classical.byContradiction',
             'iff_intro': 'Iff.intro', 'iff_left': 'Iff.mp', 'iff_right': 'Iff.mpr',
             'eq_sym': 'Eq.symm', 'eq_trans': 'Eq.trans'}
    if rule in names:
        return application(names[rule], *args)
    if rule in {'reit', 'imp_intro', 'not_intro'}:
        return args[0]
    if rule in {'imp_elim', 'not_elim'}:
        return application(args[0], args[1])
    if rule == 'true_intro':
        return 'True.intro'
    if rule == 'eq_refl':
        return 'rfl'
    raise LeanError(f'Unsupported rule: {rule}')


def export_prop(proof):
    """Preserve sharing and lexical scope of line-oriented certificates."""
    kernel.verify(proof)
    names = {name: f'p{i}' for i, name in enumerate(sorted(set().union(
        *(ast.atoms(p) for p in proof.premises), ast.atoms(proof.goal))))}

    def formula(f):
        if isinstance(f, ast.Atom):
            return names.get(f.name, 'False')
        if isinstance(f, ast.Constant):
            return 'True' if f.value else 'False'
        if isinstance(f, ast.Not):
            return f'(¬ {formula(f.operand)})'
        return f'({formula(f.left)} {OPS[f.op]} {formula(f.right)})'

    params = [f'({name} : Prop)' for name in names.values()]
    params += [f'(h{i+1} : {formula(p)})' for i, p in enumerate(proof.premises)]
    lines = [HEADER + f'theorem logos_export {" ".join(params)} : {formula(proof.goal)} := by']
    blocks = {b.assumption.number: b for b in proof.subproofs}
    scope = ()
    for line in proof.lines:
        while len(scope) > len(line.scope) or scope != line.scope[:len(scope)]:
            n = scope[-1]
            lines.append('  ' * (len(scope) + 1) + f'exact l{blocks[n].conclusion.number}')
            scope = scope[:-1]
        indent = '  ' * (len(scope) + 1)
        n = line.number
        if line.rule == 'assume':
            b = blocks[n]
            lines.append(indent + f'have b{n} : {formula(line.formula)} → '
                         f'{formula(b.conclusion.formula)} := by')
            lines.append(indent + f'  intro l{n}')
            scope = line.scope
            continue
        args = [f'l{i}' for i in line.refs] + [f'b{i}' for i in line.blocks]
        if line.rule == 'not_elim':
            args.reverse()  # propositional calculus stores positive premise first
        expr = f'h{n}' if line.rule == 'premise' else logical_term(line.rule, args)
        lines.append(indent + f'have l{n} : {formula(line.formula)} := {expr}')
    lines.append(f'  exact l{proof.lines[-1].number}')
    return '\n'.join(lines) + '\n'


class FOLTranslator:
    """Use numeric, disjoint Lean identifiers; never splice input symbol names."""

    def __init__(self, root, premises, goal, theory=None):
        fol_kernel.verify(root, premises, goal)
        if theory is not None:
            validate_formula(goal)
            validate_premises(premises, theory)
        self.theory = theory
        self.domain = 'Nat' if theory else 'D'
        self.counter = 0
        predicates, functions, variables = {}, {}, set()
        for f in (*premises, goal):
            p, g = fo.signature(f)
            predicates.update(p)
            functions.update(g)
            variables.update(fo.free_variables(f))
        self.pred = {k: (f'p{i}', v) for i, (k, v) in enumerate(sorted(predicates.items()))}
        self.fun = {k: (f'f{i}', v) for i, (k, v) in enumerate(sorted(functions.items()))}
        self.var = {k: f'v{i}' for i, k in enumerate(sorted(variables))}

    def fresh(self):
        self.counter += 1
        return f'x{self.counter}'

    def default(self):
        return '0' if self.theory else '(@Classical.choice D inhabitedD)'

    def term(self, t, bound, eigen):
        if isinstance(t, fo.Var):
            return bound.get(t.name, self.var.get(t.name, self.default()))
        args = [self.term(a, bound, eigen) for a in t.args]
        if not args and t.name in eigen:
            return eigen[t.name]
        if self.theory and t.name in {'zero', 'succ', 'add', 'mul'}:
            names = {'zero': '0', 'succ': 'Nat.succ', 'add': 'Nat.add', 'mul': 'Nat.mul'}
            return application(names[t.name], *args)
        if not self.theory and t.name in self.fun:
            return application(self.fun[t.name][0], *args)
        # Internal symbols absent from the sequent have arbitrary interpretations.
        return self.default()

    def formula(self, f, bound=None, eigen=None):
        bound = {} if bound is None else bound
        eigen = {} if eigen is None else eigen
        if isinstance(f, fo.Pred):
            if f.name not in self.pred or self.theory:
                return 'False'
            return application(self.pred[f.name][0], *(self.term(t, bound, eigen) for t in f.args))
        if isinstance(f, fo.Eq):
            return f'({self.term(f.left, bound, eigen)} = {self.term(f.right, bound, eigen)})'
        if isinstance(f, fo.Truth):
            return 'True' if f.value else 'False'
        if isinstance(f, fo.Neg):
            return f'(¬ {self.formula(f.operand, bound, eigen)})'
        if isinstance(f, fo.Conn):
            return (f'({self.formula(f.left, bound, eigen)} {OPS[f.op]} '
                    f'{self.formula(f.right, bound, eigen)})')
        name = self.fresh()
        q = '∀' if f.kind == fo.Quantifier.FORALL else '∃'
        return (f'({q} {name} : {self.domain}, '
                f'{self.formula(f.body, {**bound, f.variable.name: name}, eigen)})')

    def proof(self, node, context, eigen):
        f, r, kids = node.formula, node.rule, node.children
        target = self.formula(f, eigen=eigen)

        def sub(i):
            return self.proof(kids[i], context, eigen)

        def abstract(i, assumption, name=None, local=None):
            name = name or self.fresh()
            local = eigen if local is None else local
            typ = self.formula(assumption, eigen=local)
            body = self.proof(kids[i], (*context, (assumption, name)), local)
            return f'(fun ({name} : {typ}) => {body})'

        if r == 'hyp':
            expr = next(name for p, name in reversed(context) if fo.alpha_equivalent(p, f))
        elif r in {'imp_intro', 'not_intro'}:
            expr = abstract(0, f.left if r == 'imp_intro' else f.operand)
        elif r == 'or_elim':
            disj = kids[0].formula
            expr = logical_term(r, [sub(0), abstract(1, disj.left), abstract(2, disj.right)])
        elif r == 'forall_intro':
            name = self.fresh()
            local = {**eigen, node.term.name: name}
            expr = f'(fun ({name} : {self.domain}) => {self.proof(kids[0], context, local)})'
        elif r == 'forall_elim':
            expr = application(sub(0), self.term(node.term, {}, eigen))
        elif r == 'exists_intro':
            expr = application('Exists.intro', self.term(node.term, {}, eigen), sub(0))
        elif r == 'exists_elim':
            name = self.fresh()
            local = {**eigen, node.term.name: name}
            assumption = fo.instantiate(kids[0].formula, node.term)
            branch = abstract(1, assumption, local=local)
            expr = application('Exists.elim', sub(0), f'(fun ({name} : {self.domain}) => {branch})')
        elif r == 'eq_subst':
            name = self.fresh()
            motive = self.formula(node.template, {node.variable.name: name}, eigen)
            equality = application(
                'congrArg', f'(fun ({name} : {self.domain}) => {motive})', sub(0)
            )
            expr = application('Eq.mp', equality, sub(1))
        else:
            expr = logical_term(r, [sub(i) for i in range(len(kids))])
        return f'(show {target} from {expr})'

    def arithmetic_axiom(self, f):
        names = ('Nat.succ_ne_zero', '(fun x y h => Nat.succ.inj h)', 'Nat.add_zero',
                 'Nat.add_succ', 'Nat.mul_zero', 'Nat.mul_succ')
        for axiom, name in zip(AXIOMS, names):
            if fo.alpha_equivalent(f, axiom):
                return name
        if not is_induction(f):
            raise LeanError('Unsupported arithmetic premise')
        binders, bound = [], {}
        while isinstance(f, fo.Quant):
            name = self.fresh()
            binders.append(f'({name} : Nat)')
            bound[f.variable.name] = name
            f = f.body
        h, n, ih = self.fresh(), self.fresh(), self.fresh()
        v = self.fresh()
        motive = self.formula(f.right.body, {**bound, f.right.variable.name: v})
        return (f'(fun {" ".join([*binders, h])} => '
                f'Nat.rec (motive := fun ({v} : Nat) => {motive}) '
                f'(And.left {h}) (fun {n} {ih} => And.right {h} {n} {ih}))')

    def export(self, root, premises, goal):
        params = [] if self.theory else ['(D : Type)', '(inhabitedD : Nonempty D)']
        if not self.theory:
            for table, result in ((self.pred, 'Prop'), (self.fun, 'D')):
                params += [f'({name} : {" → ".join(["D"] * arity + [result])})'
                           for name, arity in table.values()]
            params += [f'({name} : D)' for name in self.var.values()]
        assumptions = [(p, f'h{i}') for i, p in enumerate(premises)]
        if not self.theory:
            params += [f'({name} : {self.formula(p)})' for p, name in assumptions]
        result = self.formula(goal)
        body = self.proof(root, assumptions, {})
        lines = [HEADER + f'theorem logos_export {" ".join(params)} : {result} := by']
        if self.theory:
            lines += [f'  have {name} : {self.formula(p)} := {self.arithmetic_axiom(p)}'
                      for p, name in assumptions]
        lines.append('  exact ' + body)
        return '\n'.join(lines) + '\n'


def export_fol(root, premises, goal, *, theory=None):
    return FOLTranslator(root, premises, goal, theory).export(root, premises, goal)
