"""Check a klt binary against the pin in layout/toolchain.json.

The one version and capability check for scripts/setup-env.sh (which runs this
file) and the layout/ runners (which import it). Importing it runs nothing and
needs neither klt nor KLayout, and it works under `python -I`.
"""

import argparse
import json
import subprocess
from pathlib import Path

PIN = Path(__file__).resolve().with_name("toolchain.json")


def check(hint, klt="klt", extra=()):
    """Exit 1 unless `klt` reports the pinned version and has every required command.

    `hint` ends the message by saying how this caller installs klt; `extra`
    names commands the caller needs beyond the pinned list. An unreadable pin
    or an empty list fails: neither may pass as "nothing to check".
    """
    try:
        pin = json.loads(PIN.read_text())["klt"]
        version, spec, commands = (pin[key] for key in ("version_reported", "install_spec", "klt_required_commands"))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Cannot read the klt pin from {PIN}: {type(error).__name__}: {error}")
    if not (isinstance(commands, list) and commands and all(isinstance(c, str) and c for c in commands)):
        raise SystemExit(f"{PIN}: klt.klt_required_commands must be a non-empty list of command names")
    # `klt --lvs --help` prints the top-level usage and exits 0, so an option would pass the probe.
    for command in commands:
        if command.startswith("-"):
            raise SystemExit(f"{PIN}: klt.klt_required_commands entry {command!r} is an option, not a command name")
    fix = f"install {spec} {hint}"

    def run(*args):
        try:
            return subprocess.run([klt, *args], check=False, capture_output=True, text=True)
        except OSError as error:
            raise SystemExit(f"Cannot run {klt}: {error.strerror}, {fix}")

    proc = run("--version")
    found = proc.stdout.strip()
    if proc.returncode or found != f"klt {version}":
        raise SystemExit(f"Found {found or f'no version from {klt}'}, {fix}")
    for command in [*commands, *extra]:
        if run(command, "--help").returncode:
            raise SystemExit(f"Missing klt {command}, {fix}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split(".")[0])
    parser.add_argument("--klt", required=True, help="the klt binary to check")
    parser.add_argument("--hint", required=True, help="how the caller installs klt")
    a = parser.parse_args()
    check(a.hint, klt=a.klt)
