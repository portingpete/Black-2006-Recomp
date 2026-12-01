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

for candidate in "$project_root/.work/host-tools/current/bin/python3" python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -I -c 'import bz2, lzma, runpy, ssl, sys, zlib
if sys.version_info[:2] != (3, 12): sys.exit(1)
runpy.run_path(sys.argv[1])' "$script" >/dev/null 2>&1; then
        exec "$candidate" -I "$script" "$@"
    fi
done

# Stage each bootstrap privately. Publish only the verified archive to a persistent cache.
cache=
keep=0
arguments=("$@")
for (( i = 0; i < ${#arguments[@]}; i++ )); do
    case ${arguments[i]} in
        --cache) cache=${arguments[i+1]:?--cache needs a directory}; i=$((i+1)) ;;
        --cache=*) cache=${arguments[i]#--cache=} ;;
        --keep-downloads) keep=1 ;;
    esac
done
if (( keep )) && [[ -z $cache ]]; then cache="$project_root/.work/downloads/host-tools"; fi
mkdir -p -- "$project_root/.work"
scratch=$(mktemp -d -- "$project_root/.work/bootstrap-python.XXXXXXXX")
part=
cleanup() {
    rm -rf -- "$scratch"
    if [[ -n $part ]]; then rm -f -- "$part"; fi
}
trap cleanup EXIT
if [[ -z $cache ]]; then
    cache="$scratch/downloads"
    arguments+=(--cache "$cache")
fi
mkdir -p -- "$cache"
archive="$cache/cpython-3.12.16+20261124-x86_64-unknown-linux-gnu-install_only.tar.gz"
checked() { [[ -f $1 ]] && printf '%s  %s\n' "$python_sha256" "$1" | sha256sum --check --status; }
if ! checked "$archive"; then
    part=$(mktemp -- "$cache/.black-python.XXXXXXXX")
    echo "Downloading $python_url"
    if command -v curl >/dev/null 2>&1; then
        curl -fL --retry 3 -o "$part" "$python_url"
    elif command -v wget >/dev/null 2>&1; then
        wget -O "$part" "$python_url"
    else
        echo 'Downloading the build tools needs curl or wget.' >&2
        exit 1
    fi
    checked "$part" || { echo "Checksum mismatch for $python_url" >&2; exit 1; }
    mv -f -- "$part" "$archive"
    part=
fi
tar -xzf "$archive" -C "$scratch"
"$scratch/python/bin/python3" -I "$script" "${arguments[@]}"
