import os
import signal
import sys

PR_SET_PDEATHSIG = 1
LAUNCHER_SOURCE = """
import ctypes, os, signal, sys
expected_parent = int(sys.argv[1])
libc = ctypes.CDLL(None, use_errno=True)
if libc.prctl(%d, int(signal.SIGKILL), 0, 0, 0) != 0:
    os._exit(126)
if os.getppid() != expected_parent:
    os._exit(126)
os.execvp(sys.argv[2], sys.argv[2:])
""" % PR_SET_PDEATHSIG


def command_killed_with_parent(command):
    return [sys.executable, "-I", "-c", LAUNCHER_SOURCE, str(os.getpid()), *[str(part) for part in command]]
