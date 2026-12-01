"""Run a command only when the machine is quiet (shared-machine benchmarks)."""
import os
import subprocess
import time


def load1():
    return os.getloadavg()[0]


def wait_for_load(max_load=8.0, poll_s=30.0, timeout_s=None, log=print, sleep=time.sleep, now=time.monotonic):
    """Block until the 1-minute load average is below max_load. Return True, or False on timeout."""
    start = now()
    while True:
        load = load1()
        if load < max_load:
            return True
        if timeout_s is not None and now() - start > timeout_s:
            return False
        log(f'[guard] load {load:.1f} >= {max_load:g}, waiting')
        sleep(poll_s)


def run_when_idle(cmd, max_load=8.0, poll_s=30.0, timeout_s=None):
    """wait_for_load, then run cmd (list). Return its exit code, or 75 (EX_TEMPFAIL) if the load never dropped."""
    if not wait_for_load(max_load, poll_s, timeout_s):
        return 75
    return subprocess.call(cmd)
