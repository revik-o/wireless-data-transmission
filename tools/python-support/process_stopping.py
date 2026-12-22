import subprocess

from host_platform import is_windows


def stop_process(process: subprocess.Popen, exit_timeout_seconds: float) -> None:
    if process.poll() is None:
        _request_exit(process)
    try:
        process.wait(timeout=exit_timeout_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _request_exit(process: subprocess.Popen) -> None:
    if is_windows():
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
    else:
        process.terminate()
