import os
import shutil

SYSTEM_ADMINISTRATION_DIRECTORIES = ("/usr/local/sbin", "/usr/sbin", "/sbin")


class ExecutableMissing(Exception):
    pass


def find_executable(name):
    search_path = os.pathsep.join([os.environ.get("PATH", ""), *SYSTEM_ADMINISTRATION_DIRECTORIES])
    return shutil.which(name, path=search_path)


def require_executable(name):
    path = find_executable(name)
    if path is None:
        raise ExecutableMissing(f"{name} is not installed")
    return path
