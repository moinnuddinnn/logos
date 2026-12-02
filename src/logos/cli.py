"""Command-line interface for LOGOS."""

import argparse
import json
from itertools import chain

from logos import __version__, doctor
from logos.arithmetic import cli as pa_cli
from logos.benchmark import cli as benchmark_cli
from logos.datasets import DatasetError, audit_dataset, generate, write_dataset
from logos.lean import cli as lean_cli
from logos.library import cli as library_cli
from logos.logic import fol_cli, fol_proof_cli
from logos.logic.ast import atoms, format_formula, format_tree
from logos.logic.normal_forms import (
    DEFAULT_MAX_NODES,
    NormalForm,
    TransformationError,
    eliminate_implications,
    equivalent,
    is_normal_form,
    normalize,
    simplify,
)
from logos.logic.semantics import (
    DEFAULT_MAX_ATOMS,
    SemanticError,
    analyze,
    entails,
    truth_table,
)
from logos.neural.encoded_data import export_encoded
from logos.neural.encoding import (
    DEFAULT_MAX_TOKENS,
    FEATURE_NAMES,
    LABELS,
    TOKENS,
    EncodingError,
    State,
    encode,
)
from logos.parser.parser import ParseError, parse
from logos.parser.tokenizer import TokenizeError, tokenize
from logos.proof.deduction import ProofError, Rule, format_proof
from logos.proof.script import load_script
from logos.search.actions import Trace
from logos.search.prover import (
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_LINES,
    DEFAULT_MAX_STATES,
    Status,
    prove,
)
from logos.training import ann_cli, mcts_cli, prediction_cli, rl_cli, search_cli
from logos.verification.certificate import fingerprint, load_certificate, save_certificate
from logos.verification.kernel import VerificationError, verify
from logos.workspace import cli as workspace_cli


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
    consequence.add_argument(
        "--premise", action="append", default=[], help="Repeat for each premise"
    )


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


def _normal_commands(commands):
    compare = commands.add_parser("equivalent", help="Check logical equivalence")
    compare.add_argument("formula")
    compare.add_argument("other")
    compare.add_argument("--max-atoms", type=int, default=DEFAULT_MAX_ATOMS)
    normal = commands.add_parser("normalize", help="Convert to an equivalent normal form")
    normal.add_argument("--form", choices=[form.value for form in NormalForm], required=True)
    simple = commands.add_parser("simplify", help="Apply local Boolean identities")
    eliminate = commands.add_parser("eliminate", help="Remove implication and biconditional")
    for command in (normal, simple, eliminate):
        command.add_argument("formula")
        command.add_argument("--max-nodes", type=int, default=DEFAULT_MAX_NODES)
        command.add_argument("--ascii", action="store_true")


def _run_normal(args):
    formula = parse(args.formula)
    if args.command == "equivalent":
        result = equivalent(formula, parse(args.other), max_atoms=args.max_atoms)
        print(f"Equivalent: {result.equivalent}")
        print(f"Valuations examined: {result.examined}")
        print(f"Countermodel: {_witness(result.countermodel)}")
        return
    if args.command == "normalize":
        result = normalize(formula, args.form, max_nodes=args.max_nodes)
        if not is_normal_form(result, args.form):
            raise TransformationError("Internal normal-form shape check failed")
    elif args.command == "simplify":
        result = simplify(formula, max_nodes=args.max_nodes)
    else:
        result = eliminate_implications(formula, max_nodes=args.max_nodes)
    print(format_formula(result, ascii=args.ascii))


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
    _normal_commands(commands)
    deduction = commands.add_parser("deduce", help="Execute a JSON natural deduction script")
    deduction.add_argument("path")
    deduction.add_argument("--ascii", action="store_true")
    deduction.add_argument("--certificate", help="Export a checked JSON certificate")
    checker = commands.add_parser("verify", help="Independently check a proof certificate")
    checker.add_argument("path")
    checker.add_argument("--goal", help="Require this exact parsed goal")
    checker.add_argument("--premise", action="append", help="Require this ordered premise list")
    checker.add_argument("--theorem", action="store_true", help="Require no external premises")
    automatic = commands.add_parser("prove", help="Search for an independently checked proof")
    automatic.add_argument("formula")
    automatic.add_argument("--premise", action="append", default=[])
    automatic.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    automatic.add_argument("--max-states", type=int, default=DEFAULT_MAX_STATES)
    automatic.add_argument("--max-lines", type=int, default=DEFAULT_MAX_LINES)
    automatic.add_argument("--max-atoms", type=int, default=DEFAULT_MAX_ATOMS)
    automatic.add_argument("--ascii", action="store_true")
    automatic.add_argument("--certificate", help="Export only a verified proof")
    automatic.add_argument("--model", help="Optional ANN checkpoint for action ordering")
    automatic.add_argument("--trace", help="Write bounded search decisions to a new JSON file")
    automatic.add_argument("--trace-limit", type=int, default=2000)
    data = commands.add_parser("dataset-generate", help="Generate verified proof data")
    data.add_argument("--output", required=True)
    data.add_argument("--count", type=int, default=100)
    data.add_argument("--seed", type=int, default=42)
    data.add_argument("--formula-depth", type=int, default=2)
    data.add_argument("--atom-count", type=int, default=5)
    data.add_argument("--max-states", type=int, default=10000)
    data.add_argument("--max-attempts", type=int)
    audit = commands.add_parser("dataset-check", help="Audit dataset and all proof certificates")
    audit.add_argument("path")
    encoder = commands.add_parser("encode", help="Encode a local mathematical state")
    encoder.add_argument("formula")
    encoder.add_argument("--premise", action="append", default=[])
    export = commands.add_parser("dataset-encode", help="Audit and encode a source dataset")
    export.add_argument("path")
    export.add_argument("--output", required=True)
    for command in (encoder, export):
        command.add_argument("--order", choices=["prefix", "postfix"], default="prefix")
        command.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    commands.add_parser("rules", help="List natural deduction rules")
    ann_cli.register(commands)
    prediction_cli.register(commands)
    search_cli.register(commands)
    mcts_cli.register(commands)
    rl_cli.register(commands)
    fol_cli.register(commands)
    fol_proof_cli.register(commands)
    pa_cli.register(commands)
    lean_cli.register(commands)
    library_cli.register(commands)
    benchmark_cli.register(commands)
    workspace_cli.register(commands)
    doctor.register(commands)
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor.run(args)
    if args.command == "info":
        print(f"LOGOS {__version__}\nEngine: Neuro-Symbolic\nStage: Interactive Theorem Workspace")
    elif args.command == "workspace":
        return workspace_cli.run(args)
    elif args.command in library_cli.COMMANDS | benchmark_cli.COMMANDS:
        try:
            return (benchmark_cli.run(args) if args.command in benchmark_cli.COMMANDS
                    else library_cli.run(args))
        except ImportError:
            parser.exit(2, "logos: install NumPy support with pip install -e '.[ann]'\n")
        except (ValueError, OSError, RecursionError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in pa_cli.COMMANDS | lean_cli.COMMANDS:
        try:
            return pa_cli.run(args) if args.command in pa_cli.COMMANDS else lean_cli.run(args)
        except (ValueError, OSError, RecursionError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in fol_cli.COMMANDS | fol_proof_cli.COMMANDS:
        try:
            return (fol_cli.run(args) if args.command in fol_cli.COMMANDS
                    else fol_proof_cli.run(args))
        except (ValueError, OSError, RecursionError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in mcts_cli.COMMANDS | rl_cli.COMMANDS:
        try:
            return rl_cli.run(args) if args.command in rl_cli.COMMANDS else mcts_cli.run(args)
        except ImportError:
            parser.exit(2, "logos: install NumPy support with pip install -e '.[ann]'\n")
        except (ValueError, OSError, RecursionError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command == "search-benchmark":
        try:
            search_cli.run(args)
        except ImportError:
            parser.exit(2, "logos: install NumPy support with pip install -e '.[ann]'\n")
        except (ValueError, OSError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in {"ann-check", "ann-train", "ann-evaluate"} | prediction_cli.COMMANDS:
        try:
            if args.command in prediction_cli.COMMANDS:
                prediction_cli.run(args)
            else:
                ann_cli.run(args)
        except ImportError:
            parser.exit(2, "logos: install NumPy support with pip install -e '.[ann]'\n")
        except (ValueError, OSError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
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
    elif args.command in {"equivalent", "normalize", "simplify", "eliminate"}:
        try:
            _run_normal(args)
        except (TokenizeError, ParseError, SemanticError, TransformationError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in {"dataset-generate", "dataset-check"}:
        try:
            if args.command == "dataset-generate":
                config = {name: getattr(args, name) for name in (
                    "count", "seed", "formula_depth", "atom_count", "max_states", "max_attempts"
                )}
                records, outcomes = generate(**config)
                manifest = write_dataset(args.output, records, config, outcomes)
                stats = manifest["statistics"]
                print(f"Dataset saved: {args.output}")
                print(f"Attempts: {outcomes['attempts']}")
            else:
                stats = audit_dataset(args.path)
                print("Dataset verified: True")
            print(f"Problems: {stats['problems']}; examples: {stats['examples']}")
            for split, counts in stats["splits"].items():
                print(f"{split}: {counts['problems']} problems, {counts['examples']} examples")
        except (DatasetError, OSError, VerificationError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command in {"encode", "dataset-encode"}:
        try:
            if args.command == "encode":
                state = State(parse(args.formula), tuple(parse(p) for p in args.premise))
                row = encode(state, order=args.order, max_tokens=args.max_tokens)
                print(json.dumps({"tokens": [TOKENS[i] for i in row.input_ids],
                                  "input_ids": row.input_ids, "segment_ids": row.segment_ids,
                                  "features": row.features, "feature_dim": len(FEATURE_NAMES),
                                  "label_count": len(LABELS)}, indent=2))
            else:
                manifest = export_encoded(args.path, args.output, order=args.order,
                                          max_tokens=args.max_tokens)
                print(f"Encoded dataset saved: {args.output}")
                print(f"Vocabulary: {len(TOKENS)}; features: {len(FEATURE_NAMES)}; labels: {len(LABELS)}")
                for split, stats in manifest["splits"].items():
                    print(f"{split}: {stats['examples']} examples; max length: {stats['max_length']}")
        except (EncodingError, DatasetError, OSError, ParseError, TokenizeError,
                VerificationError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
    elif args.command == "rules":
        for rule in Rule:
            print(rule.value)
    elif args.command == "deduce":
        try:
            proof = load_script(args.path)
            if args.certificate:
                save_certificate(proof, args.certificate)
        except (ProofError, TokenizeError, ParseError, VerificationError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        print(format_proof(proof, ascii=args.ascii))
        print("Goal established: " + format_formula(proof.goal, ascii=args.ascii))
        if args.certificate:
            print("Certificate saved: " + args.certificate)
    elif args.command == "prove":
        try:
            policy = search_cli.policy_for(args.model)
            trace = Trace(args.trace_limit) if args.trace else None
            result = prove(
                parse(args.formula), tuple(parse(p) for p in args.premise),
                max_depth=args.max_depth, max_states=args.max_states,
                max_lines=args.max_lines, max_atoms=args.max_atoms, scorer=policy, trace=trace,
            )
            if trace is not None:
                search_cli.save_trace(args.trace, trace, result)
            if result.proof is not None and args.certificate:
                save_certificate(result.proof, args.certificate)
        except ImportError:
            parser.exit(2, "logos: install NumPy support with pip install -e '.[ann]'\n")
        except (ValueError, OSError, RecursionError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        if policy is not None:
            print(f"Guidance: neural; policy calls: {policy.calls}; fallbacks: {policy.fallbacks}")
        print(f"Status: {result.status.value}")
        print(f"Search work: {result.states}; depth: {result.depth}")
        print(f"Valuations examined: {result.valuations}")
        if result.status == Status.PROVED:
            print(format_proof(result.proof, ascii=args.ascii))
            print("Independently verified: True")
            if args.certificate:
                print("Certificate saved: " + args.certificate)
        elif result.status == Status.COUNTERMODEL:
            print("Countermodel: " + _witness(result.countermodel))
            return 1
        else:
            print("Reason: " + result.reason)
            return 3
    elif args.command == "verify":
        try:
            if args.theorem and args.premise:
                raise VerificationError("Cannot combine --theorem and --premise")
            proof = load_certificate(args.path)
            expected = () if args.theorem else (
                tuple(parse(p) for p in args.premise) if args.premise else None
            )
            result = verify(proof, expected_goal=parse(args.goal) if args.goal is not None else None,
                            expected_premises=expected)
            digest = fingerprint(proof)
        except (VerificationError, TokenizeError, ParseError) as exc:
            parser.exit(2, f"logos: error: {exc}\n")
        print("Verified: True")
        print("Goal: " + format_formula(proof.goal))
        print("Premises: " + (", ".join(map(format_formula, proof.premises)) or "(none)"))
        print(f"Checked lines: {result.checked_lines}")
        used = ", ".join(map(str, sorted(result.premise_lines))) or "(none)"
        print("Used premise lines: " + used)
        print("SHA-256: " + digest)
    else:
        parser.print_help()
    return 0
