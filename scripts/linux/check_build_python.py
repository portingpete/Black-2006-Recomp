"""Probe pip seeding or prepare a build environment for the selected interpreter."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def build_python(directory):
    executable = Path(sys._base_executable).resolve()
    key = hashlib.sha256(os.fsencode(executable) + sys.version.encode()).hexdigest()[:16]
    environment = directory / key
    environment.mkdir(parents=True, exist_ok=True)
    python = environment / 'bin/python'
    fd = os.open(environment, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if not python.is_file() or subprocess.run(
                [python, '-Im', 'pip', '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            venv.EnvBuilder(with_pip=True, symlinks=True).create(environment)
    finally:
        os.close(fd)
    return python


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-env', type=Path)
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required')
    if args.build_env:
        print(build_python(args.build_env))
    else:
        # Distributions can install ensurepip without its wheels. Exercise the same seeding operation as the build.
        with tempfile.TemporaryDirectory() as probe:
            venv.EnvBuilder(with_pip=True, symlinks=True).create(probe)
        print(sys.version.split()[0])
