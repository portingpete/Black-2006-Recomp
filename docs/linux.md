# Linux with Wine or Proton

This release runs the Windows game on **x86_64 Linux through Wine or Proton**.
It needs an AVX2 CPU. The Direct3D 11 renderer is translated by Wine or DXVK; this
is a compatibility build. **BLACK Launcher** itself is a native Linux program
(X11 or Wayland, and a graphics driver with Vulkan); it starts the game in Wine.

## Build entirely on Linux

The starter contains the compiled launcher and all host source. Open the launcher
(**BLACK Settings.sh**) to set up your disc in `game/`, then choose **Build the game**: it runs the
Linux build below and shows its progress. No Windows installation, VM,
PowerShell, Visual Studio, or files copied from Windows are required to build.

### Build tools

No build packages need to be installed. When any build tool is missing, **Install what's missing** on the
launcher's build page (or **Build BLACK.sh**) downloads them into the release folder, once:

- LLVM 18: clang-cl, lld-link, llvm-lib, llvm-rc and llvm-mt
- CMake 3.31 and Ninja
- Python 3.12 with venv/pip
- a host C/C++ compiler for the Rust build scripts: clang with a glibc 2.39 / GCC 13 sysroot from Ubuntu 24.04

That is about 1.2 GB to download; 500 MB is kept in `.work/host-tools/`. Every download is pinned by URL and
SHA-256 in `scripts/linux/host_tools.py`. Only bash, curl or wget, tar and sha256sum are needed from the
system. To download them ahead of time, run `bash scripts/linux/host-tools.sh`. Wine is not downloaded; see
[Wine](#wine).

Source checkouts also need Git to record the revision in the build report. Release archives carry that revision in their manifest.

Once downloaded, these tools are used first, even where the system has its own, so every build uses the same
versions. `BLACK_HOST_TOOLS=system` uses only the system's tools and never downloads.
`BLACK_HOST_TOOLS=download` downloads and uses them even when the system has everything.

Known limitation: the downloaded `llvm-mt` comes from LLVM's official release, which is built without libxml2, so
it cannot merge manifests. The game's build does not run it (CMake embeds the manifest through lld-link), but
custom build changes that call `mt` need the distribution's `llvm-18`.

To use your distribution's tools instead, or to build the native launcher from a git clone (it needs a C++20
standard library with `std::format`, GCC 13 or newer, and the X11/Wayland development packages), on Ubuntu 24.04
install:

```bash
sudo apt-get update
sudo apt-get install -y build-essential clang-18 clang-tools-18 llvm-18 lld-18 \
  python3-venv cmake ninja-build git ca-certificates libx11-dev libxrandr-dev \
  libxinerama-dev libxcursor-dev libxi-dev libwayland-dev wayland-protocols libxkbcommon-dev
```

Extract the complete release onto a writable, case-sensitive Linux filesystem,
then open **Build BLACK.sh**, or run:

```bash
cd '/path/to/BLACK-0.1.0-alpha.5'
bash './Build BLACK.sh'
```

The build downloads pinned XboxRecomp and DSP56300 source, native Linux Rust
1.98.1, and xwin 0.10.0. xwin obtains Microsoft SDK 10.0.26100 and CRT
14.44.17.14 headers/import libraries directly from Microsoft; their licenses
apply and the build accepts the SDK license. These are build inputs, not a
Windows installation. SDK case aliases require a case-sensitive filesystem;
for WSL, use its Linux home directory rather than `/mnt/c` or another Windows drive.

Linux Python translates your own XBE, Linux clang-cl/LLD compile/link the game
and Rust audio core, and the system compiler builds the native launcher. Wine is
not used during generation or compilation. All tools/dependencies stay in
`.work/host-tools/`, `.work/linux-toolchain/` and `.work/python-venvs/`, and the runtime sources are the `third_party/` submodules; the script does not alter
your shell profile or install system packages. It writes
`bin/black_xbox_recomp.exe` and **BLACK Launcher** into the release folder. Languages
are built locally from your original English bank. No game code or bank binaries
are distributed.

CMake keeps separate build trees for each toolchain, so switching between system and downloaded compilers preserves incremental builds.

The first build may take several minutes and needs network access and several
GB of free disk space. Two compiler jobs are used by default; set
`BLACK_BUILD_JOBS=4` if you have enough memory. `bash scripts/setup-linux.sh
--skip-generate` rebuilds existing locally generated code. The private
`build-linux-wine/linux-build-provenance.json` records tool/input/output hashes.

## Move an existing Windows build (optional)

You can also use **Build BLACK.cmd** on Windows and copy that folder to Linux. Keep
`build-vs2022/Release/black_xbox_recomp.exe`, or put that executable in
`bin/black_xbox_recomp.exe`. Keep `game/`, `subtitles/`, `black-release.json`, root
`.sh` files and `scripts/linux/` together, and build the native launcher there
(`cd launcher && cmake --preset linux-release && cmake --build --preset linux-release`,
then copy `build-launcher-linux/bin/BLACK Launcher` to the folder). Also copy
`local/language-banks/` if you generated additional languages. You may omit the
other build intermediates and dependency checkouts after building.

## Wine

Install Wine using your distribution's instructions. Its 64-bit Windows runtime and
graphics drivers must work. The launcher runs the game in a private prefix at
`<release folder>/.wine`; it does not use the default `~/.wine` prefix.

For Vulkan-capable GPUs, DXVK provides Direct3D 11 acceleration. Install it into
the same prefix using your distribution's tooling or `WINEPREFIX="$PWD/.wine"
winetricks dxvk`. Wine's built-in renderer can also be used, with performance and
feature differences. Setup may require network access and additional 32-bit Wine
packages. Install Wine and its runtime dependencies through your distribution.

Install the native **d3dcompiler_47** into the same prefix for Kelvin GPU shaders:

```bash
WINEPREFIX="$PWD/.wine" winetricks d3dcompiler_47
```

Wine 9.0's built-in shader compiler rejected a Kelvin shader during validation
and the game fell back to its CPU renderer. The native compiler enabled the
Kelvin GPU backend. Winetricks normally sets its native override; if needed,
run with `WINEDLLOVERRIDES=d3dcompiler_47=n,b`. This DLL is not bundled.

Open **Play BLACK.sh** to play straight away (`BLACK Launcher --play`). Open
**BLACK Settings.sh** for the launcher's menu: your disc, settings, saves and Play.
Archive extraction preserves executable permissions; if your file manager needs
them restored, run:

```bash
chmod +x ./*.sh './BLACK Launcher'
./'BLACK Settings.sh'
./'Play BLACK.sh'
```

File managers vary in how they open executable scripts. **Install Linux Shortcuts.sh**
creates **Play BLACK.desktop** and **BLACK Settings.desktop** in this folder using
Python 3. Allow launching/trust these files if your desktop asks. The shortcuts use
absolute paths, so rerun the installer after moving the folder. Scripts locate
their own folder and work when launched from another working directory.

`BLACK_WINE=/absolute/path/to/wine` selects another Wine binary and
`BLACK_WINEPREFIX=/absolute/path/to/prefix` selects an existing dedicated prefix.
The launcher reads them when it starts the game.

## Steam Proton

After building, close Steam and choose **Add to Steam** in BLACK Launcher.
Select your local account and confirm, then restart Steam. Existing shortcuts
are backed up before BLACK is added. Keep the installation in the same folder.
The shortcut targets the native **BLACK Launcher** with `--play`; leave Steam's
forced compatibility tool disabled for this entry. It uses the launcher's
configured Wine route unless you supply the Proton environment below.

The launcher runs the game through Proton when `BLACK_PROTON` names a Proton
script, with the same environment for both entry points:

```bash
export BLACK_PROTON='/path/to/Steam/steamapps/common/Proton Experimental/proton'
export STEAM_COMPAT_CLIENT_INSTALL_PATH='/path/to/Steam'
./'BLACK Settings.sh'
./'Play BLACK.sh'
```

The launcher uses `<release folder>/.proton` as the game's compatibility data.
`BLACK_COMPAT_DATA_PATH=/absolute/path` overrides that location.
The Wine and Proton routes use separate prefixes; pick one for normal play.

## Saves, diagnostics and limitations

Settings and shader cache use `local/`. Native saves use `save/`, `game/UDATA/`
and `game/TDATA/`. Back up all three save locations with the game closed.
Do not remove the release folder when it contains progress you want to keep.
Session logs are in `reports/launcher-*/`.

The native C++ launcher builds and passes its core and headless UI tests on
Ubuntu 24.04 with warnings as errors. A live native Linux launcher session has
not been validated. The game validation below used the earlier C#/.NET launcher
under Wine.

Validation generated and built the complete game and the earlier launchers with Linux
tools on Ubuntu 24.04. The resulting game was tested under WSLg with Wine 9.0,
Wine Mono 9.0.0 and a fresh dedicated prefix. The native shader compiler was
downloaded and extracted on Linux; it enabled the Kelvin Direct3D 11 backend.
The game played opening movies, reached the title and first mission, and responded
to movement, camera, fire and reload input. The separate settings entry point
opened its live window. Tests used external timeouts and the remaining game child
was explicitly stopped afterward. WSL exposed software graphics, so this does not
establish hardware GPU performance or full-mission stability on Linux. Audio was
not assessed. Proton launch routing and shared paths are covered by automated
tests; a real Proton playthrough has not been tested.

The output targets Windows x64 and runs through Wine/Proton. A Linux-hosted build
does not replace the game's Windows APIs with a native Linux renderer. Audio,
controllers, GPU drivers and fullscreen behavior can differ among Wine/Proton
versions. Later missions, Steam Deck and Proton versions are not automatically
validated by launcher tests.

Upstream documentation: [Wine](https://www.winehq.org/documentation),
[Proton](https://github.com/ValveSoftware/Proton),
[DXVK](https://github.com/doitsujin/dxvk),
[Winetricks](https://github.com/Winetricks/winetricks).
