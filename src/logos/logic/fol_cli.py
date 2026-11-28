"""Command-line interface for first-order syntax operations."""

import json

from logos.logic.first_order import (
    Var,
    alpha_equivalent,
    bound_variables,
    format_formula,
    format_tree,
    free_variables,
    instantiate,
    signature,
    substitute,
)
from logos.parser.first_order import parse_formula, parse_term

COMMANDS = {"fol-parse", "fol-alpha", "fol-substitute", "fol-instantiate"}


def register(commands):
    parse = commands.add_parser("fol-parse", help="Parse and inspect a first-order formula")
    parse.add_argument("formula")
    parse.add_argument("--tree", action="store_true")
    parse.add_argument("--symbols", action="store_true")
    alpha = commands.add_parser("fol-alpha", help="Check equivalence up to bound-variable names")
    alpha.add_argument("formula")
    alpha.add_argument("other")
    sub = commands.add_parser("fol-substitute", help="Capture-avoiding free-variable substitution")
    sub.add_argument("formula")
    sub.add_argument("--var", required=True, help="Variable name without ?")
    sub.add_argument("--term", required=True)
    inst = commands.add_parser("fol-instantiate", help="Instantiate one outer binder (syntax only)")
    inst.add_argument("formula")
    inst.add_argument("--term", required=True)
    for command in (parse, sub, inst):
        command.add_argument("--ascii", action="store_true")


def run(args):
    formula = parse_formula(args.formula)
    if args.command == "fol-alpha":
        print(f"Alpha-equivalent: {alpha_equivalent(formula, parse_formula(args.other))}")
        return 0
    if args.command == "fol-substitute":
        formula = substitute(formula, Var(args.var), parse_term(args.term))
    elif args.command == "fol-instantiate":
        formula = instantiate(formula, parse_term(args.term))
    print(format_formula(formula, ascii=args.ascii))
    if args.command == "fol-parse":
        print("Free variables: " + (", ".join(sorted(free_variables(formula))) or "(none)"))
        print("Bound variables: " + (", ".join(sorted(bound_variables(formula))) or "(none)"))
        if args.tree:
            print(format_tree(formula))
        if args.symbols:
            preds, funcs = signature(formula)
            print(json.dumps({"predicates": preds, "functions": funcs}, sort_keys=True))
    return 0
