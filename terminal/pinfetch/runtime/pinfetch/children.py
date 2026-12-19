"""Lifetime of synchronous content commands in the single-threaded panel."""
import os
import signal
import subprocess

_active = None


def cancel():
    child = _active
    if child is not None:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def capture(command, *, timeout, check=False, **kwargs):
    """Also stop grandchildren inheriting a shell command's stdout pipe."""
    global _active
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          process_group=0, **kwargs) as child:
        _active = child
        try:
            stdout, stderr = child.communicate(timeout=timeout)
        except BaseException:
            cancel()
            child.wait()
            raise
        finally:
            _active = None
        result = subprocess.CompletedProcess(command, child.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        return result
