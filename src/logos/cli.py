"""Command-line interface for LOGOS."""

import argparse
from itertools import chain

from logos import __version__
from logos.logic.ast import atoms, format_formula, format_tree
from logos.logic.semantics import (
    DEFAULT_MAX_ATOMS,
    SemanticError,
    analyze,
    entails,
    truth_table,
)
from logos.parser.parser import ParseError, parse
from logos.parser.tokenizer import TokenizeError, tokenize


def _witness(valuation):
    if valuation is None:
        return "(none)"
    return ", ".join(f"{name}={'T' if value else 'F'}" for name, value in valuation.items()) or "{}"


def _semantic_commands(commands):
    summary = commands.add_parser("evaluate", help="Classify a formula over all valuations")
    table = commands.add_parser("truth-table", help="Print the truth table of a formula")
    consequence = commands.add_parser("entails", help="Check classical semantic entailment")
    for command in (summary, table, consequence):
        command.add_argument("formula", help="Formula or conclusion")
        command.add_argument("--max-atoms", type=int, default=DEFAULT_MAX_ATOMS)
    consequence.add_argument("--premise", action="append", default=[], help="Repeat for each premise")


def _run_semantics(args):
    formula = parse(args.formula)
    if args.command == "evaluate":
        result = analyze(formula, max_atoms=args.max_atoms)
        print(f"Classification: {result.classification.value}")
        print("Variables: " + (", ".join(result.variables) or "(none)"))
        print(f"Valuations examined: {result.examined}")
        print(f"True: {result.true_count}; False: {result.examined - result.true_count}")
        print(f"Valid: {result.valid}")
        print(f"Satisfiable: {result.satisfiable}")
        print(f"Model: {_witness(result.model)}")
        print(f"Countermodel: {_witness(result.countermodel)}")
    elif args.command == "truth-table":
        rows = truth_table(formula, max_atoms=args.max_atoms)
        first = next(rows)
        print(" | ".join((*first[0], "Result")))
        for valuation, value in chain((first,), rows):
            print(" | ".join("T" if v else "F" for v in (*valuation.values(), value)))
    else:
        result = entails(tuple(parse(p) for p in args.premise), formula, max_atoms=args.max_atoms)
        print(f"Entailed: {result.valid}")
        print(f"Valuations examined: {result.examined}")
        print(f"Countermodel: {_witness(result.countermodel)}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="logos", description="Neuro-symbolic theorem prover")
    parser.add_argument("--version", action="version", version=f"LOGOS {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("info", help="Display framework information")
    lexer = commands.add_parser("tokenize", help="Tokenize a propositional formula")
    lexer.add_argument("formula")
    syntax = commands.add_parser("parse", help="Parse and format a propositional formula")
    syntax.add_argument("formula")
    syntax.add_argument("--tree", action="store_true", help="Display syntax tree")
    syntax.add_argument("--ascii", action="store_true", help="Use ASCII logical operators")
    syntax.add_argument("--atoms", action="store_true", help="List distinct atoms")
    _semantic_commands(commands)
    args = parser.parse_args(argv)
    if args.command == "info":
        print(f"LOGOS {__version__}\nEngine: Neuro-Symbolic\nStage: Classical Semantics")
    elif args.command == "tokenize":
        try:
            tokens = tokenize(args.formula)
        except TokenizeError as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        for token in tokens:
            print(f"{token.position:>4}  {token.kind.value:<8}  {token.text!r}")
    elif args.command == "parse":
        try:
            formula = parse(args.formula)
        except (TokenizeError, ParseError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        print(format_formula(formula, ascii=args.ascii))
        if args.tree:
            print(format_tree(formula))
        if args.atoms:
            print("Atoms: " + (", ".join(sorted(atoms(formula))) or "(none)"))
    elif args.command in {"evaluate", "truth-table", "entails"}:
        try:
            _run_semantics(args)
        except (TokenizeError, ParseError, SemanticError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    else:
        parser.print_help()
    return 0
