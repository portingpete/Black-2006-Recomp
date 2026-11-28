#!/usr/bin/env bash
# Downloads the Linux build tools (LLVM 18, CMake, Ninja, Python, a host C/C++ compiler) into .work/host-tools,
# once; see host_tools.py. setup-linux.sh and BLACK Launcher run it when the system lacks any of them. Needs only
# bash, curl or wget, tar and sha256sum: when the system has no Python 3.12, the pinned one is fetched first to
# run host_tools.py. Arguments are passed to host_tools.py (--cache DIR, --keep-downloads).
set -euo pipefail
project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
script="$project_root/scripts/linux/host_tools.py"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'The build tools are for x86_64 Linux.' >&2; exit 1; }

# The same Python as PINS['python'] in host_tools.py (test_host_tools.py checks that they match)
python_url='https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.12.16%2B20261124-x86_64-unknown-linux-gnu-install_only.tar.gz'
python_sha256='6774c7f49ee21c1723f7ac91961a5bf9f3ee3ae6e4d82ff58bd358958b546461'

python=
for candidate in "$project_root/.work/host-tools/current/bin/python3" python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' 2>/dev/null; then
        python=$candidate
        break
    fi
done
# --cache DIR also holds this Python
cache="$project_root/.work/downloads/host-tools"
arguments=("$@")
for (( i = 0; i + 1 < ${#arguments[@]}; i++ )); do
    if [[ ${arguments[i]} == --cache ]]; then cache=${arguments[i+1]}; fi
done
if [[ -z $python ]]; then
    mkdir -p -- "$cache"
    archive="$cache/cpython-3.12.16+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz"
    checked() { [[ -f $archive ]] && printf '%s  %s\n' "$python_sha256" "$archive" | sha256sum --check --status; }
    if ! checked; then
        echo "Downloading $python_url"
        if command -v curl >/dev/null 2>&1; then
            curl -fL --retry 3 -o "$archive.part" "$python_url"
        elif command -v wget >/dev/null 2>&1; then
            wget -O "$archive.part" "$python_url"
        else
            echo 'Downloading the build tools needs curl or wget.' >&2
            exit 1
        fi
        mv -f -- "$archive.part" "$archive"
        checked || { rm -f -- "$archive"; echo "Checksum mismatch for $python_url" >&2; exit 1; }
    fi
    bootstrap="$cache/bootstrap"
    rm -rf -- "$bootstrap"
    mkdir -p -- "$bootstrap"
    tar -xzf "$archive" -C "$bootstrap"
    python="$bootstrap/python/bin/python3"
fi
exec "$python" -I "$script" "$@"
