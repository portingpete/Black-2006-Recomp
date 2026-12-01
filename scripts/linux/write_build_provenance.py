#!/usr/bin/env python3
"""Record Linux compiler, input and output bindings beside the private build."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess


CMAKE_TOOLS = {'BLACK_CLANG_CL': 'clang-cl', 'BLACK_LLD_LINK': 'lld-link', 'BLACK_LLVM_LIB': 'llvm-lib',
               'BLACK_LLVM_RC': 'llvm-rc', 'BLACK_LLVM_MT': 'llvm-mt', 'CMAKE_MAKE_PROGRAM': 'ninja',
               'CMAKE_COMMAND': 'cmake'}


def select_build_dir(base):
    # CMake and Cargo cache tools on first use. Reuse that configuration when switching back.
    paths = []
    for name in (*CMAKE_TOOLS.values(), 'cc', 'c++'):
        program = shutil.which(name)
        if not program:
            raise RuntimeError(f'Missing build tool {name}')
        paths.append(str(Path(program).resolve(strict=True)))
    key = hashlib.sha256(json.dumps(paths).encode()).hexdigest()[:16]
    return base / 'toolchains' / key


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            sha.update(block)
    return sha.hexdigest()


def source_revision(root):
    if (root / '.git').exists():
        return subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    marker = root / 'black-release.json'
    if marker.is_file():
        revision = json.loads(marker.read_text())['source_commit']
        if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-fA-F]{40}', revision):
            raise RuntimeError('Release manifest has an invalid source revision.')
        return revision
    # Unversioned source downloads can still build; do not invent a revision.
    return None


def record_tools(root, build, require_bundle=False):
    from host_tools import WRAPPED_TOOLS

    bundle = (root / '.work/host-tools/current').resolve()
    bundled_bin = bundle / 'bin'
    tools = {}
    for program in ('clang-cl', 'lld-link', 'llvm-lib', 'c++', 'rustc', 'cargo', 'xwin', 'cmake', 'ninja'):
        command = shutil.which(program)
        if not command:
            raise RuntimeError(f'Missing build tool {program}')
        resolved = Path(command).resolve()
        record = {}
        if program in ('rustc', 'cargo'):
            resolved = Path(subprocess.check_output(
                ['rustup', 'which', '--toolchain', '1.98.1', program], text=True).strip()).resolve()
        elif program != 'xwin':
            if require_bundle and resolved != (bundled_bin / program).resolve():
                raise RuntimeError(f'{program} was selected outside the downloaded bundle: {command}')
            if resolved == bundled_bin / program and program in WRAPPED_TOOLS:
                script, driver = WRAPPED_TOOLS[program]
                if resolved.read_bytes() != script.encode('utf-8'):
                    raise RuntimeError(f'Unexpected build tool wrapper: {resolved}')
                record.update(wrapper=str(resolved), wrapper_sha256=digest(resolved))
                resolved = (bundle / driver).resolve(strict=True)
        with resolved.open('rb') as stream:
            if stream.read(4) != b'\x7fELF':
                raise RuntimeError(f'Build tool is not Linux ELF: {resolved}')
        record.update(path=str(resolved), sha256=digest(resolved))
        tools[program] = record
        if program in ('clang-cl', 'lld-link', 'c++', 'rustc', 'cargo', 'xwin', 'cmake', 'ninja'):
            # LLVM selects clang-cl/lld-link behavior from argv[0], even though
            # their aliases resolve to the same underlying ELF driver.
            tools[program]['version'] = subprocess.check_output([command, '--version'], text=True).splitlines()[0]
    compiler_info = next((build / 'CMakeFiles').glob('*/CMakeCCompiler.cmake')).read_text()
    compiler = re.search(r'set\(CMAKE_C_COMPILER "([^"]+)"\)', compiler_info).group(1)
    if Path(compiler).resolve() != Path(tools['clang-cl'].get('wrapper', tools['clang-cl']['path'])):
        raise RuntimeError('The recorded CMake compiler differs from native Linux clang-cl.')
    if require_bundle:
        cache = dict(re.findall(r'^([A-Za-z_]+):(?:FILEPATH|INTERNAL)=(.+)$',
                                (build / 'CMakeCache.txt').read_text(), re.MULTILINE))
        for key, name in CMAKE_TOOLS.items():
            if key not in cache or Path(cache[key]).resolve() != (bundled_bin / name).resolve():
                raise RuntimeError(f'CMake selected {key}={cache.get(key)} outside the downloaded bundle')
    return tools


def write_provenance(root, tools):
    sources = []
    for directory in ('src', 'cmake', 'scripts', 'third_party/xboxrecomp/src', 'third_party/xboxrecomp/templates'):
        for path in sorted((root / directory).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                sources.append(path)
    marker = root / 'src/recomp/gen/post_transform_audit.json'
    data = {'host_system': platform.system(), 'host_machine': platform.machine(),
            'target': 'x86_64-pc-windows-msvc', 'windows_installation_used': False,
            'source_commit': source_revision(root),
            'retail_xbe_sha256': digest(root / 'game/default.xbe'), 'tools': tools,
            'sdk_versions': json.loads((root / '.work/linux-toolchain/sdk-versions.json').read_text()),
            'generated_audit_sha256': digest(marker),
            'inputs': {str(path.relative_to(root)): digest(path) for path in sources},
            'outputs': {str(path.relative_to(root)): digest(path) for path in [root / 'bin/black_xbox_recomp.exe',
                        root / 'BLACK Launcher']}}
    report = root / 'build-linux-wine/linux-build-provenance.json'
    report.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    print('Linux build provenance: ' + str(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--select-build-dir', type=Path, metavar='BASE')
    mode.add_argument('--build-dir', type=Path, metavar='BUILD')
    mode.add_argument('--check-bundled-tools', type=Path, metavar='BUILD',
                        help='verify the downloaded tools used by an asset-free CMake build')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.select_build_dir:
        print(select_build_dir(args.select_build_dir))
    elif args.check_bundled_tools:
        record_tools(root, args.check_bundled_tools, require_bundle=True)
        print('Verified downloaded compiler, linker and build tools.')
    else:
        build = args.build_dir or select_build_dir(root / 'build-linux-wine')
        if not args.build_dir and not build.exists():
            build = root / 'build-linux-wine'  # legacy flat build tree
        write_provenance(root, record_tools(root, build))
