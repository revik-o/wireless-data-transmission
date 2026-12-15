import os
import platform
import re
import subprocess
from pathlib import Path

from x11_display import DisplayQueryError, describe_display

WEBVIEW_PACKAGE_NAMES = ("webkit2gtk-4.1", "webkit2gtk-4.0")


def read_text_file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_cpu_model(cpu_information: str) -> str:
    match = re.search(r"^model name\s*:\s*(.+)$", cpu_information, re.MULTILINE)
    return match.group(1).strip() if match else "unknown"


def parse_logical_core_count(cpu_information: str) -> int:
    return len(re.findall(r"^processor\s*:", cpu_information, re.MULTILINE))


def parse_total_memory_mebibytes(memory_information: str) -> int | None:
    match = re.search(r"^MemTotal:\s+(\d+) kB", memory_information, re.MULTILINE)
    return int(match.group(1)) // 1024 if match else None


def parse_operating_system_name(release_information: str) -> str:
    match = re.search(r'^PRETTY_NAME="?([^"\n]+)"?$', release_information, re.MULTILINE)
    return match.group(1) if match else platform.system()


def run_for_output(command: list[str]) -> str | None:
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


def webview_version() -> str:
    for package_name in WEBVIEW_PACKAGE_NAMES:
        version = run_for_output(["pkg-config", "--modversion", package_name])
        if version:
            return f"WebKitGTK development package {version} (pkg-config {package_name})"
    return "unknown"


def window_manager_name(display: str) -> str:
    check = run_for_output(["xprop", "-display", display, "-root", "_NET_SUPPORTING_WM_CHECK"])
    if not check:
        return "none or unknown"
    window = re.search(r"(0x[0-9a-fA-F]+)", check)
    if window is None:
        return "none or unknown"
    name = run_for_output(["xprop", "-display", display, "-id", window.group(1), "_NET_WM_NAME"])
    quoted = re.search(r'"([^"]+)"', name or "")
    return quoted.group(1) if quoted else "none or unknown"


def describe_host(display: str, graphical_backend: str | None) -> dict:
    cpu_information = read_text_file("/proc/cpuinfo")
    try:
        x_server = describe_display(display)
        display_server = {
            "measuredDisplay": display,
            "xServerVendor": x_server.vendor,
            "xServerRelease": x_server.release,
            "screenWidthPixels": x_server.width,
            "screenHeightPixels": x_server.height,
            "windowManager": window_manager_name(display),
        }
    except DisplayQueryError as failure:
        display_server = {"measuredDisplay": display, "queryFailure": str(failure)}
    display_server["sessionType"] = os.environ.get("XDG_SESSION_TYPE", "unknown")
    display_server["graphicalBackendOverride"] = graphical_backend or "none"
    return {
        "cpuModel": parse_cpu_model(cpu_information),
        "logicalCoreCount": parse_logical_core_count(cpu_information),
        "memoryMebibytes": parse_total_memory_mebibytes(read_text_file("/proc/meminfo")),
        "operatingSystem": parse_operating_system_name(read_text_file("/etc/os-release")),
        "kernel": platform.release(),
        "displayServer": display_server,
        "webView": webview_version(),
    }
