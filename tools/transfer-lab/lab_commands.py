import subprocess


class CommandFailed(Exception):
    pass


def run_checked(command):
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        output = (completed.stderr or completed.stdout).strip()
        raise CommandFailed(f"{' '.join(str(part) for part in command)} exited with {completed.returncode}: {output}")
    return completed.stdout
