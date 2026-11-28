"""Command-line interface for LOGOS."""

import argparse

from logos import __version__
from logos.logic.ast import atoms, format_formula, format_tree
from logos.parser.parser import ParseError, parse
from logos.parser.tokenizer import TokenizeError, tokenize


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
    args = parser.parse_args(argv)
    if args.command == "info":
        print(f"LOGOS {__version__}\nEngine: Neuro-Symbolic\nStage: Syntax / Parser")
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
    else:
        parser.print_help()
    return 0
