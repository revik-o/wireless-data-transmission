import hashlib
import os
from pathlib import Path

from lab_commands import CommandFailed, run_checked
from lab_executables import ExecutableMissing, require_executable

MEBIBYTE = 1024 * 1024
DEFAULT_HEADROOM_BYTES = 64 * MEBIBYTE
FAT32_FILE_SYSTEM = "vfat"


def mount_tmpfs(directory, size_bytes):
    Path(directory).mkdir(parents=True, exist_ok=True)
    run_checked(["mount", "-t", "tmpfs", "-o", f"size={size_bytes}", "tmpfs", str(directory)])


def unmount(directory):
    try:
        run_checked(["umount", str(directory)])
    except CommandFailed:
        pass


def create_fat32_image(image_path, size_bytes):
    with open(image_path, "wb") as image:
        image.truncate(size_bytes)
    run_checked([require_executable("mkfs.vfat"), "-F", "32", str(image_path)])


def mount_fat32_image(image_path, directory):
    Path(directory).mkdir(parents=True, exist_ok=True)
    run_checked(["mount", "-t", FAT32_FILE_SYSTEM, "-o", "loop", str(image_path), str(directory)])


def used_bytes(directory):
    status = os.statvfs(directory)
    return (status.f_blocks - status.f_bfree) * status.f_frsize


class TmpfsDestination:
    def __init__(self, directory, size_bytes):
        self.directory = Path(directory)
        self.size_bytes = size_bytes
        mount_tmpfs(directory, size_bytes)

    def limit_free_space(self, free_bytes):
        run_checked(["mount", "-o", f"remount,size={used_bytes(self.directory) + free_bytes}", "tmpfs", str(self.directory)])

    def release_free_space(self):
        run_checked(["mount", "-o", f"remount,size={self.size_bytes}", "tmpfs", str(self.directory)])

    def unmount(self):
        unmount(self.directory)


class Fat32Destination:
    def __init__(self, directory, image_path, size_bytes):
        self.directory = Path(directory)
        self.image_path = Path(image_path)
        try:
            create_fat32_image(image_path, size_bytes)
            mount_fat32_image(image_path, directory)
        except (OSError, CommandFailed, ExecutableMissing):
            self.image_path.unlink(missing_ok=True)
            raise

    def unmount(self):
        unmount(self.directory)
        self.image_path.unlink(missing_ok=True)


def mount_destination(storage, payload_bytes, directory, image_path):
    kind = storage.get("kind", "tmpfs")
    if kind == "fat32Image":
        return Fat32Destination(directory, image_path, storage["sizeBytes"])
    return TmpfsDestination(directory, storage.get("sizeBytes", payload_bytes + DEFAULT_HEADROOM_BYTES))


def digest_of(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_canaries(directory, seed):
    canaries = {}
    for index in range(2):
        path = Path(directory) / f"canary-{index}.txt"
        path.write_text(f"canary {seed} {index}\n")
        canaries[path.name] = digest_of(path)
    return canaries
