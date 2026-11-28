"""Load verified certificates and run Lean without invoking a shell."""
import subprocess
import tempfile
from pathlib import Path

from logos.arithmetic import certificate as pa_certificate
from logos.lean.translate import LeanError, export_fol, export_prop
from logos.verification import fol_certificate
from logos.verification.certificate import load_certificate


def translate_certificate(path, kind):
    if kind == 'prop':
        return export_prop(load_certificate(path))
    if kind == 'fol':
        root, premises, goal, _ = fol_certificate.load(path)
        return export_fol(root, premises, goal)
    if kind in {'pa', 'recursive'}:
        root, premises, goal, _ = pa_certificate.load(path, theory=kind)
        return export_fol(root, premises, goal, theory=kind)
    raise LeanError('Unknown certificate kind')


def invoke(args, timeout):
    if not 1 <= timeout <= 300:
        raise LeanError('Timeout must be between 1 and 300 seconds')
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        raise LeanError('Lean executable not found; install elan and the pinned toolchain') from exc
    except subprocess.TimeoutExpired as exc:
        raise LeanError('Lean process timed out') from exc
    if result.returncode != 0:
        diagnostic = (result.stdout + '\n' + result.stderr).strip()
        raise LeanError(
            f'Lean rejected the source (exit {result.returncode}):\n{diagnostic[:16000]}'
        )
    return result.stdout.strip()


def version(executable='lean', timeout=30):
    return invoke([executable, '--version'], timeout)


def check_source(source, *, executable='lean', timeout=60):
    # Only generated source is passed here by the CLI. No arbitrary Lean files are executed.
    with tempfile.TemporaryDirectory(prefix='logos-lean-') as folder:
        path = Path(folder) / 'Certificate.lean'
        path.write_text(source, encoding='utf-8')
        return invoke([executable, str(path)], timeout)
