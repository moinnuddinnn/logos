"""Interactive terminal and reproducible workspace scripts."""
from pathlib import Path

from logos.workspace.session import HELP, Session


def register(commands):
    command = commands.add_parser('workspace', help='Open interactive theorem workspace')
    command.add_argument('--script', help='Run workspace commands from a text file')


def run(args):
    session = Session()
    if args.script:
        try:
            with Path(args.script).open(encoding='utf-8') as stream:
                for number, line in enumerate(stream, 1):
                    try:
                        result = session.execute(line)
                    except (ValueError, OSError, RecursionError, ImportError) as exc:
                        print(f'Workspace line {number}: {exc}')
                        return 2
                    if result is None:
                        return 0
                    if result:
                        print(f'Workspace line {number}: command returned {result}')
                        return result
        except OSError as exc:
            print(f'Workspace: {exc}')
            return 2
        return 0
    print(HELP)
    while True:
        try:
            line = input(f'logos:{session.mode}> ')
            result = session.execute(line)
            if result is None:
                return 0
            if result:
                print(f'Command returned {result}; type help to continue.')
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print('\nInterrupted; session retained.')
        except (ValueError, OSError, RecursionError, ImportError) as exc:
            print(f'Workspace: {exc}')
