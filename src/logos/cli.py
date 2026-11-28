"""Command-line interface for LOGOS."""

import argparse

from logos import __version__
from logos.parser.tokenizer import TokenizeError, tokenize


def main(argv=None):
    parser = argparse.ArgumentParser(prog="logos", description="Neuro-symbolic theorem prover")
    parser.add_argument("--version", action="version", version=f"LOGOS {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("info", help="Display framework information")
    lexer = commands.add_parser("tokenize", help="Tokenize a propositional formula")
    lexer.add_argument("formula")
    args = parser.parse_args(argv)
    if args.command == "info":
        print(f"LOGOS {__version__}\nEngine: Neuro-Symbolic\nStage: Foundation / Tokenizer")
    elif args.command == "tokenize":
        try:
            tokens = tokenize(args.formula)
        except TokenizeError as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        for token in tokens:
            print(f"{token.position:>4}  {token.kind.value:<8}  {token.text!r}")
    else:
        parser.print_help()
    return 0
