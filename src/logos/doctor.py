"""Bounded, non-destructive diagnostics for LOGOS."""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
from dataclasses import asdict, dataclass
from http.client import HTTPConnection
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from logos import __version__
from logos.workspace.session import Session


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str
    duration_ms: int = 0


class DiagnosticError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise DiagnosticError(message)


def process(args, root, timeout=20):
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS='1',
        OMP_NUM_THREADS='1',
        MKL_NUM_THREADS='1'
    )

    with subprocess.Popen(
        args,
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding='utf-8',
        errors='replace',
        start_new_session=True,
    ) as child:

        try:
            output, _ = child.communicate(timeout=timeout)

        except subprocess.TimeoutExpired:

            if os.name == 'posix':
                os.killpg(child.pid, signal.SIGKILL)
            else:
                child.kill()

            child.communicate()
            raise

        return child.returncode, output


def checked(args, root, timeout=20):
    code, output = process(args, root, timeout)

    require(
        code == 0,
        'Subprocess returned nonzero status'
    )

    return output


def probe(name, function):
    start = monotonic()

    try:
        status, detail = function()

    except subprocess.TimeoutExpired:
        status, detail = 'FAIL', 'Diagnostic timed out'

    except DiagnosticError as exc:
        status, detail = 'FAIL', str(exc)

    except Exception as exc:  # noqa: BLE001
        # Avoid exposing raw exception messages,
        # private paths or database credentials.
        status = 'FAIL'
        detail = f'Diagnostic failed ({type(exc).__name__})'

    return Check(
        name,
        status,
        detail,
        int((monotonic() - start) * 1000)
    )


def kernel(root, mode, goal, wrong_goal, lean=False):
    session = Session(mode=mode, goal=goal)

    with TemporaryDirectory(
        prefix='logos-doctor-'
    ) as directory:

        path = str(Path(directory) / 'proof.json')

        cli = [sys.executable, '-m', 'logos']

        checked(
            cli + session.proof_args(path),
            root
        )

        require(
            Path(path).is_file(),
            'No certificate produced'
        )

        checked(
            cli + session.verify_args(path),
            root
        )

        session.goal = wrong_goal

        code, _ = process(
            cli + session.verify_args(path),
            root
        )

        require(
            code == 2,
            'Mismatched goal was not rejected as expected'
        )

        if lean:
            checked(
                cli + [
                    'lean-verify',
                    path,
                    '--kind', mode,
                    '--timeout', '30'
                ],
                root,
                45
            )

    return (
        'PASS',
        'Generated and checked certificate; rejected mismatched goal'
    )


def numpy_check():

    if find_spec('numpy') is None:
        return 'SKIP', 'Optional ann extra is not installed'

    import numpy as np

    require(
        int(np.array([1, 2]) @ np.array([3, 4])) == 11,
        'Incorrect numerical result'
    )

    return 'PASS', f'NumPy {np.__version__}: dot product checked'


def storage_check():

    modules = ('sqlalchemy', 'alembic')

    if not all(find_spec(name) is not None for name in modules):
        return 'SKIP', 'Install the optional studio extra for storage checks'

    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory

    from logos.storage import repository

    with TemporaryDirectory(
        prefix='logos-doctor-db-'
    ) as directory:

        path = Path(directory) / 'test.sqlite3'
        store = repository.Workspace(path)

        try:

            project = store.create_project('Doctor')

            snapshot = store.save(
                project['id'],
                'Identity',
                '',
                {'goal': 'P -> P'}
            )

            config = Config()

            config.set_main_option(
                'script_location',
                str(
                    Path(repository.__file__).with_name('migrations')
                ).replace('%', '%%')
            )

            heads = set(
                ScriptDirectory.from_config(config).get_heads()
            )

            with store.engine.connect() as connection:

                actual = set(
                    MigrationContext.configure(
                        connection
                    ).get_current_heads()
                )

            require(
                actual == heads and bool(heads),
                'Migration head mismatch'
            )

        finally:
            store.close()

        store = repository.Workspace(path)

        try:

            require(
                store.get(
                    project['id'],
                    snapshot['id']
                ) == snapshot,
                'Persistence round trip failed'
            )

        finally:
            store.close()

    return 'PASS', 'Temporary SQLite migration, write and reopen checked'


def presence(path):

    if path.is_file():
        return 'PRESENT', 'Resource exists; contents not tested'

    return 'SKIP', 'Optional resource not found'


def postgres_configuration():

    if os.environ.get('LOGOS_WORKSPACE_URL'):

        if os.environ.get('LOGOS_WORKSPACE_DB'):
            return 'FAIL', 'Conflicting SQLite path and PostgreSQL URL'

        if find_spec('psycopg') is None:
            return 'FAIL', 'Configured PostgreSQL requires the postgres extra'

        return 'PRESENT', 'PostgreSQL configured; connection not attempted'

    return 'SKIP', 'PostgreSQL not configured'


def node_check(root):

    node = shutil.which('node')

    if node is None:
        return 'SKIP', 'Node.js not installed'

    output = checked(
        [node, '--version'],
        root
    ).strip()

    version = re.fullmatch(
        r'v(\d+)\.(\d+)\.(\d+)',
        output
    )

    require(
        version is not None,
        'Invalid Node version'
    )

    require(
        tuple(map(int, version.groups())) >= (22, 12, 0),
        'Node is too old'
    )

    return 'PASS', output


def toolchain(root, name, enabled):

    executable = shutil.which(name)

    if executable is None:
        return (
            'FAIL' if enabled else 'SKIP',
            f'{name} not found'
        )

    if not enabled:
        return (
            'PRESENT',
            'Executable detected; use --toolchains for active checks'
        )

    if name == 'lean':

        kernel(
            root,
            'prop',
            'P -> P',
            'Q -> Q',
            lean=True
        )

        return 'PASS', 'Lean checked a generated LOGOS certificate'

    checked(
        [executable, '--version'],
        root,
        30
    )

    return 'PASS', 'Lake version command succeeded'


def mathlib_check(root):

    with TemporaryDirectory(
        prefix='logos-doctor-lean-'
    ) as directory:

        path = Path(directory) / 'Doctor.lean'

        path.write_text(
            'import Mathlib\n'
            'example : (2 : Nat) + 2 = 4 := by norm_num\n',
            encoding='utf-8'
        )

        checked(
            ['lake', 'env', 'lean', str(path)],
            root,
            120
        )

    return 'PASS', 'Mathlib import and arithmetic example checked'


def api_check(port):

    connection = HTTPConnection(
        '127.0.0.1',
        port,
        timeout=3
    )

    try:

        connection.request(
            'POST',
            '/api/validate',
            body=b'{"goal":"P -> P"}',
            headers={'Content-Type': 'application/json'}
        )

        response = connection.getresponse()
        data = response.read(4097)

        require(
            response.status == 200 and len(data) <= 4096,
            'Validation endpoint failed'
        )

        require(
            json.loads(data) == {'valid': True},
            'Unexpected response'
        )

    finally:
        connection.close()

    return 'PASS', 'Loopback validation endpoint responded correctly'


def diagnose(
    root,
    *,
    core_only=False,
    toolchains=False,
    mathlib=False,
    api_port=None
):

    root = Path(root).resolve()

    checks = [
        Check(
            'Python runtime',
            'PASS',
            sys.version.split()[0]
        )
    ]

    for mode, goal, wrong in (
        ('prop', 'P -> P', 'Q -> Q'),
        ('fol', 'forall x. x=x', 'forall x. P(x)'),
        (
            'pa',
            'add(succ(zero),succ(zero))=succ(succ(zero))',
            'zero=succ(zero)'
        ),
        (
            'recursive',
            'add(zero,zero)=zero',
            'add(zero,zero)=succ(zero)'
        ),
    ):

        checks.append(
            probe(
                f'{mode} kernel',
                lambda mode=mode, goal=goal, wrong=wrong: kernel(root, mode, goal, wrong)
            )
        )

    if not core_only:

        checks.extend([
            probe('NumPy', numpy_check),

            probe(
                'SQLite and Alembic',
                storage_check
            ),

            probe(
                'PostgreSQL configuration',
                postgres_configuration
            ),

            probe(
                'Node.js',
                lambda: node_check(root)
            ),

            probe(
                'Studio dependencies',
                lambda: presence(
                    root / 'studio/node_modules/vite/bin/vite.js'
                )
            ),

            probe(
                'ANN checkpoint',
                lambda: presence(
                    root / 'runs/ann-v1/model.npz'
                )
            ),

            probe(
                'RL checkpoint',
                lambda: presence(
                    root / 'runs/rl-v1/model.npz'
                )
            ),

            probe(
                'Mathlib index',
                lambda: presence(
                    root / 'runs/mathlib/nat.jsonl'
                )
            ),

            probe(
                'Lean',
                lambda: toolchain(root, 'lean', toolchains)
            ),

            probe(
                'Lake',
                lambda: toolchain(root, 'lake', toolchains)
            ),
        ])

    if mathlib:
        checks.append(
            probe(
                'Mathlib compilation',
                lambda: mathlib_check(root)
            )
        )

    if api_port is not None:
        checks.append(
            probe(
                'Local API',
                lambda: api_check(api_port)
            )
        )

    return {
        'schema': 1,
        'version': __version__,
        'ok': all(item.status != 'FAIL' for item in checks),
        'checks': [asdict(item) for item in checks]
    }


def port_number(value):

    import argparse

    try:
        port = int(value)

    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            'Expected a port from 1 to 65535'
        ) from exc

    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(
            'Expected a port from 1 to 65535'
        )

    return port


def register(commands):

    parser = commands.add_parser(
        'doctor',
        help='Diagnose the LOGOS environment'
    )

    parser.add_argument(
        '--json',
        action='store_true',
        help='Machine-readable report'
    )

    parser.add_argument(
        '--root',
        type=Path,
        default=Path.cwd(),
        help='Project root'
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        '--core-only',
        action='store_true',
        help='Skip optional detection'
    )

    group.add_argument(
        '--toolchains',
        action='store_true',
        help='Actively test Lean and Lake'
    )

    parser.add_argument(
        '--mathlib',
        action='store_true',
        help='Compile a Mathlib example'
    )

    parser.add_argument(
        '--api-port',
        type=port_number,
        help='Check a running loopback API'
    )


def run(args):

    report = diagnose(
        args.root,
        core_only=args.core_only,
        toolchains=args.toolchains,
        mathlib=args.mathlib,
        api_port=args.api_port
    )

    if args.json:

        print(
            json.dumps(report, indent=2)
        )

    else:

        print(
            f'LOGOS {__version__} — ENVIRONMENT DIAGNOSTICS'
        )

        print('=' * 76)

        for item in report['checks']:

            print(
                f"{item['name']:<28} "
                f"{item['status']:<8} "
                f"{item['detail']}"
            )

        print('=' * 76)

        print(
            'SYSTEM STATUS:',
            'CHECKS PASSED'
            if report['ok']
            else 'ISSUES DETECTED'
        )

    return 0 if report['ok'] else 1
