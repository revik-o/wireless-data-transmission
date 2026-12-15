import re
import subprocess
from dataclasses import dataclass


class DisplayQueryError(Exception):
    pass


@dataclass(frozen=True, kw_only=True)
class X11DisplayDescription:
    display: str
    width: int
    height: int
    vendor: str
    release: str


def parse_display_description(display: str, report: str) -> X11DisplayDescription:
    dimensions = re.search(r"dimensions:\s+(\d+)x(\d+) pixels", report)
    if dimensions is None:
        raise DisplayQueryError("the display report has no dimensions line")
    vendor = re.search(r"vendor string:\s+(.+)", report)
    release = re.search(r"vendor release number:\s+(\S+)", report)
    return X11DisplayDescription(
        display=display,
        width=int(dimensions.group(1)),
        height=int(dimensions.group(2)),
        vendor=vendor.group(1).strip() if vendor else "unknown",
        release=release.group(1) if release else "unknown",
    )


def describe_display(display: str) -> X11DisplayDescription:
    try:
        completed = subprocess.run(
            ["xdpyinfo", "-display", display], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as failure:
        raise DisplayQueryError(f"xdpyinfo could not be run: {failure}") from failure
    if completed.returncode != 0:
        raise DisplayQueryError(f"xdpyinfo failed for display {display}: {completed.stderr.strip()}")
    return parse_display_description(display, completed.stdout)
