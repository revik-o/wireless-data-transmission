import sys

from startup_metrics import LINUX_PLATFORM, WINDOWS_PLATFORM


def current_platform() -> str:
    if sys.platform.startswith("linux"):
        return LINUX_PLATFORM
    if sys.platform == "win32":
        return WINDOWS_PLATFORM
    raise ValueError(f"the platform {sys.platform} has no startup measurement")
