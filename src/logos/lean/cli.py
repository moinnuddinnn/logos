"""Lean certificate export and external verification CLI."""
from pathlib import Path

from logos.lean.bridge import check_source, translate_certificate, version

COMMANDS = {'lean-info', 'lean-export', 'lean-verify'}


def register(commands):
    for name in sorted(COMMANDS):
        p = commands.add_parser(name, help=name.replace('-', ' '))
        if name != 'lean-info':
            p.add_argument('path')
            p.add_argument('--kind', choices=['prop', 'fol', 'pa', 'recursive'], required=True)
        if name == 'lean-export':
            p.add_argument('--output', required=True)
        else:
            p.add_argument('--lean', default='lean')
            p.add_argument('--timeout', type=int, default=60)


def run(args):
    if args.command == 'lean-info':
        print(version(args.lean, args.timeout))
        return 0
    source = translate_certificate(args.path, args.kind)
    if args.command == 'lean-export':
        with Path(args.output).open('x', encoding='utf-8') as file:
            file.write(source)
        print(f'Lean source exported: {args.output}')
        print('Lean kernel verification: NOT RUN')
    else:
        output = check_source(source, executable=args.lean, timeout=args.timeout)
        if output:
            print(output)
        print('Lean kernel verification: PASSED')
    return 0
