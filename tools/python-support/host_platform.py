import sys

LINUX_PLATFORM = "linux"
WINDOWS_PLATFORM = "windows"
SUPPORTED_PLATFORMS = (LINUX_PLATFORM, WINDOWS_PLATFORM)


def current_platform() -> str:
    if sys.platform.startswith("linux"):
        return LINUX_PLATFORM
    if is_windows():
        return WINDOWS_PLATFORM
    raise ValueError(f"the platform {sys.platform} is not supported")


def is_windows() -> bool:
    return sys.platform == "win32"
