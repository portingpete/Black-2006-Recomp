#!/usr/bin/env python3
"""Tests for the downloaded Linux build tools: install/update rules and how setup-linux.sh uses them.

    python3 scripts/linux/test_host_tools.py

Nothing is downloaded: the tools are stand-ins.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import host_tools  # noqa: E402
from write_build_provenance import CMAKE_TOOLS, select_build_dir  # noqa: E402

REQUIRED = ('python3', 'cmake', 'ninja', 'clang-cl', 'lld-link', 'llvm-lib', 'llvm-rc', 'llvm-mt', 'cc', 'c++')
BASICS = ('bash', 'sh', 'env', 'dirname', 'readlink', 'mkdir', 'rm', 'cp', 'mv', 'ln', 'cat', 'printf', 'uname',
          'sha256sum', 'chmod', 'touch')


def fake_build(work, cache):
    (work / 'bin').mkdir()
    for name in REQUIRED:
        script = work / 'bin' / name
        script.write_text('#!/bin/sh\nexit 0\n')
        script.chmod(0o755)


class Install(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix='black host tools '))
        self.project = self.temp / 'my project'
        self.project.mkdir()

    def tearDown(self):
        shutil.rmtree(self.temp)

    def test_install_points_current_at_the_tools_once(self):
        name, installed = host_tools.install(self.project, self.temp / 'cache', build=fake_build)
        root = self.project / '.work/host-tools'
        self.assertTrue(installed)
        self.assertEqual(os.readlink(root / 'current'), name)
        self.assertTrue((root / 'current/bin/clang-cl').is_file())
        self.assertTrue((root / 'current/host-tools.json').is_file())
        calls = []
        self.assertEqual(host_tools.install(self.project, self.temp / 'cache', build=lambda *a: calls.append(a)),
                         (name, False))
        self.assertEqual(calls, [])

    def test_overlapping_installs_build_once(self):
        entered = threading.Event()
        release = threading.Event()
        another_started = threading.Event()

        def build(work, cache):
            entered.set()
            self.assertTrue(release.wait(5))
            fake_build(work, cache)

        def second_install():
            another_started.set()
            return host_tools.install(self.project, self.temp / 'cache', build=build)

        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(host_tools.install, self.project, self.temp / 'cache', build)
            self.assertTrue(entered.wait(5))
            second = pool.submit(second_install)
            self.assertTrue(another_started.wait(5))
            release.set()
            self.assertEqual(first.result(), (host_tools.identity(), True))
            self.assertEqual(second.result(), (host_tools.identity(), False))

    def test_failed_download_leaves_nothing_behind(self):
        def broken(work, cache):
            (work / 'half').write_text('x')
            raise SystemExit('Checksum mismatch')
        with self.assertRaises(SystemExit):
            host_tools.install(self.project, self.temp / 'cache', build=broken)
        root = self.project / '.work/host-tools'
        self.assertEqual(list(root.iterdir()), [])

    def test_new_pins_replace_the_old_tools_and_preserve_the_project_venv(self):
        root = self.project / '.work/host-tools'
        (root / 'old1111111111111/bin').mkdir(parents=True)
        (root / 'old1111111111111/host-tools.json').write_text('{}')
        (root / 'current').symlink_to('old1111111111111')
        venv = self.project / '.venv'
        venv.mkdir()
        (venv / 'pyvenv.cfg').write_text(f'home = {root / "old1111111111111/python/bin"}\n')
        unrelated = self.project / '.work/linux-toolchain'
        unrelated.mkdir()
        name, installed = host_tools.install(self.project, self.temp / 'cache', build=fake_build)
        self.assertTrue(installed)
        self.assertEqual(sorted(p.name for p in root.iterdir()), sorted([name, 'current']))
        self.assertTrue(venv.exists())
        self.assertTrue(unrelated.is_dir())

    def test_a_venv_from_another_checkout_is_kept(self):
        venv = self.project / '.venv'
        venv.mkdir()
        foreign = self.temp / 'other project/.work/host-tools/current/python/bin'
        foreign.mkdir(parents=True)
        (venv / 'pyvenv.cfg').write_text(f'home = {foreign}\n')
        host_tools.install(self.project, self.temp / 'cache', build=fake_build)
        self.assertTrue(venv.is_dir())

    def test_toolchain_switch_selects_and_reuses_separate_build_trees(self):
        paths = []
        for mode in ('system', 'download'):
            folder = self.temp / mode
            folder.mkdir()
            for name in (*CMAKE_TOOLS.values(), 'cc', 'c++'):
                tool = folder / name
                tool.touch(mode=0o755)
            paths.append(str(folder))
        base = self.project / 'build-linux-wine'
        selected = []
        for path in (paths[0], paths[1], paths[0]):
            with patch.dict(os.environ, PATH=path):
                selected.append(select_build_dir(base))
        self.assertNotEqual(selected[0], selected[1])
        self.assertEqual(selected[0], selected[2])

    def test_the_bootstrap_python_matches_the_pin(self):
        text = (HERE / 'host-tools.sh').read_text(encoding='utf-8')
        url = re.search(r"python_url='([^']+)'", text)[1]
        sha = re.search(r"python_sha256='([^']+)'", text)[1]
        self.assertEqual((url, sha), host_tools.PINS['python'])


class SetupLinux(unittest.TestCase):
    """setup-linux.sh in a project whose path has spaces, with only basic utilities on PATH."""

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix='black setup test '))
        self.project = self.temp / 'BLACK project'
        (self.project / 'scripts/linux').mkdir(parents=True)
        shutil.copy2(ROOT / 'scripts/setup-linux.sh', self.project / 'scripts/setup-linux.sh')
        shutil.copy2(HERE / 'check_build_python.py', self.project / 'scripts/linux')
        # The stand-in download: records that it ran, then puts stand-in tools where host_tools.py would
        stub = self.project / 'scripts/linux/host-tools.sh'
        stub.write_text('#!/usr/bin/env bash\nset -eu\nroot=$(cd -- "$(dirname -- "$0")/../.." && pwd -P)\n'
                        'echo ran >> "$root/download.log"\n'
                        'mkdir -p "$root/.work/host-tools/fake/bin"\n'
                        'ln -sfn fake "$root/.work/host-tools/current"\n'
                        'for t in ' + ' '.join(REQUIRED) + '; do printf "#!/bin/sh\\nexit 0\\n" > '
                        '"$root/.work/host-tools/fake/bin/$t"; chmod +x "$root/.work/host-tools/fake/bin/$t"; done\n')
        stub.chmod(0o755)
        self.path = self.temp / 'basic tools'
        self.path.mkdir()
        for name in BASICS:
            found = shutil.which(name)
            if found:
                (self.path / name).symlink_to(found)

    def tearDown(self):
        shutil.rmtree(self.temp)

    def run_setup(self, mode=None):
        environment = {'HOME': str(self.temp), 'PATH': str(self.path)}
        if mode:
            environment['BLACK_HOST_TOOLS'] = mode
        return subprocess.run([shutil.which('bash'), str(self.project / 'scripts/setup-linux.sh'), '--prepare-only'],
                              env=environment, capture_output=True, text=True, check=False)

    def downloads(self):
        log = self.project / 'download.log'
        return len(log.read_text().split()) if log.is_file() else 0

    def test_missing_tools_are_downloaded_and_then_used(self):
        result = self.run_setup()
        self.assertEqual(self.downloads(), 1, result.stderr)
        self.assertNotIn('Missing', result.stderr)
        # it got past the tools: the stand-in project has no submodules
        self.assertIn('is missing', result.stderr)
        self.run_setup()
        self.assertEqual(self.downloads(), 2)  # checked again each time; host_tools.py skips a current download

    def provide_system_tools(self):
        for tool in REQUIRED:
            target = self.path / tool
            target.write_text('#!/bin/sh\nexit 0\n')
            target.chmod(0o755)

    def test_python_without_venv_triggers_download(self):
        self.provide_system_tools()
        (self.path / 'python3').write_text('#!/bin/sh\n[ "$1" != -I ]\n')
        result = self.run_setup()
        self.assertEqual(self.downloads(), 1, result.stderr)
        self.assertIn('is missing', result.stderr)

    def test_populated_clone_requires_git_before_building(self):
        self.provide_system_tools()
        (self.project / '.git').mkdir()
        for path in ('third_party/xboxrecomp/CMakeLists.txt', 'third_party/dsp56300/crates/emu-ffi/Cargo.toml'):
            target = self.project / path
            target.parent.mkdir(parents=True)
            target.touch()
        result = self.run_setup('system')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing git', result.stderr)

    def test_system_mode_never_downloads(self):
        result = self.run_setup('system')
        self.assertEqual(self.downloads(), 0)
        self.assertIn('Missing python3', result.stderr)

    def test_unknown_mode_is_refused(self):
        result = self.run_setup('sometimes')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('BLACK_HOST_TOOLS must be', result.stderr)
        self.assertEqual(self.downloads(), 0)


if __name__ == '__main__':
    unittest.main()
