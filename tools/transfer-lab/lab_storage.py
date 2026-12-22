import hashlib
import subprocess
from pathlib import Path


def mount_tmpfs(directory, size_bytes):
    Path(directory).mkdir(parents=True, exist_ok=True)
    subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size_bytes}", "tmpfs", str(directory)], check=True, capture_output=True)


def unmount(directory):
    subprocess.run(["umount", str(directory)], capture_output=True)


def digest_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_canaries(directory, seed):
    canaries = {}
    for index in range(2):
        path = Path(directory) / f"canary-{index}.txt"
        path.write_text(f"canary {seed} {index}\n")
        canaries[path.name] = digest_of(path)
    return canaries
