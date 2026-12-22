import threading
import time
from collections.abc import Callable

DEFAULT_POLL_INTERVAL_SECONDS = 0.05


def wait_until(condition: Callable[[], bool], timeout_seconds: float, poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS) -> bool:
    deadline = time.monotonic() + timeout_seconds
    never_set = threading.Event()
    while True:
        if condition():
            return True
        remaining_seconds = deadline - time.monotonic()
        if remaining_seconds <= 0:
            return False
        never_set.wait(min(poll_interval_seconds, remaining_seconds))
