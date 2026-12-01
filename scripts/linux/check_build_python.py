"""Print the version of a Python suitable for the Linux game build."""
import ensurepip
import sys
import venv

if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10 or newer is required")
# Some distributions package the modules and pip wheels separately.
ensurepip.version()
print(sys.version.split()[0])
