import hashlib
import json
import os
import subprocess
from pathlib import Path

LOCK_PATH = Path(__file__).resolve().parent / "toxiproxy.lock.json"


DOWNLOAD_TIMEOUT_SECONDS = 300
DOWNLOAD_RETRIES = 3


class ToolchainError(Exception):
    pass


def cache_directory():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "wdt-transfer-lab"


def sha256_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected_sha256(lock_path=LOCK_PATH):
    return json.loads(Path(lock_path).read_text())["sha256"]


def download_with_curl(url, destination):
    subprocess.run(
        ["curl", "--proto", "=https", "--proto-redir", "=https", "--fail", "--location", "--silent", "--show-error",
         "--max-time", str(DOWNLOAD_TIMEOUT_SECONDS), "--retry", str(DOWNLOAD_RETRIES), "--output", str(destination), url],
        check=True,
    )


def fetch_toxiproxy(lock_path=LOCK_PATH, directory=None, download=download_with_curl):
    lock = json.loads(Path(lock_path).read_text())
    target = Path(directory or cache_directory()) / f"toxiproxy-server-{lock['version']}"
    if target.exists() and sha256_of(target) == lock["sha256"]:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".partial")
    download(lock["url"], partial)
    if sha256_of(partial) != lock["sha256"]:
        partial.unlink()
        raise ToolchainError(f"checksum mismatch for {lock['url']}")
    partial.chmod(0o755)
    partial.rename(target)
    return target
