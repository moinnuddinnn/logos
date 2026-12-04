"""Bounded output capture for trusted proof subprocesses."""

import os
import signal
import subprocess
from threading import Event, Thread
from time import monotonic

MAX_OUTPUT = 8_000_000


def terminate(process):
    try:
        if os.name == 'posix':
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass


def capture(args, *, timeout, env=None, max_output=MAX_OUTPUT):

    deadline = monotonic() + timeout
    data = bytearray()
    overflow = Event()
    failed = Event()

    with subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        env=env,
        start_new_session=True,
        bufsize=0,
    ) as process:

        def read():
            try:
                while chunk := process.stdout.read(65536):
                    if len(data) + len(chunk) > max_output:
                        overflow.set()
                        terminate(process)
                        return

                    data.extend(chunk)

            except OSError:
                failed.set()

        reader = Thread(target=read, daemon=True)
        reader.start()

        try:
            reader.join(max(0, deadline - monotonic()))

            if reader.is_alive():
                raise subprocess.TimeoutExpired(args, timeout)

            process.wait(
                timeout=max(0, deadline - monotonic())
            )

        except subprocess.TimeoutExpired:
            terminate(process)
            reader.join(2)

            return 124, 'Time limit exceeded. No proof accepted.'

        finally:
            if process.poll() is None:
                terminate(process)

        if overflow.is_set():
            return 125, 'Output limit exceeded. No proof accepted.'

        if failed.is_set():
            return 125, 'Output capture failed. No proof accepted.'

        return (
            process.returncode,
            data.decode('utf-8', errors='replace')[-250000:]
        )
