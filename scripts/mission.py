"""Build playable BLACK mission variants from an extracted retail game and a JSON recipe."""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import stat
import struct
import tempfile

from mission_effects import red_hit_effects


GTID_DIGITS = " -/0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
SLOTS = ("level_00", "level_01", "level_03", "level_04", "level_05", "level_06", "level_07", "level_08")


def fields(value, allowed):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f"expected an object with fields from {', '.join(allowed)}")
    return value


def weapon_name(token):
    name = ""
    for _ in range(12):
        token, digit = divmod(token, 40)
        name = GTID_DIGITS[digit] + name
    return name.rstrip()


def available_weapons(level):
    globals_data = (level.parent.parent / "GlobData.bin").read_bytes()
    header, = struct.unpack_from("<I", globals_data, 0x10)
    version, count, _, entries = struct.unpack_from("<BBHI", globals_data, header)
    if version != 2 or not 0 < count < 128:
        raise ValueError("unsupported global inventory table")
    supported = {weapon_name(struct.unpack_from("<Q", globals_data, header + entries + i * 32)[0])
                 for i in range(count)}
    return sorted(p.stem.upper() for p in (level / "fpguns").glob("*.db")
                  if re.fullmatch(r"bg1_[a-z0-9]+", p.stem.lower())
                  and p.stem.upper() in supported and p.with_suffix(".wdd").is_file())


def weapon_id(name, available):
    if name not in available:
        raise ValueError(f"weapon {name!r} unavailable here. Choose from {', '.join(available)}")
    token = 0
    for ch in name.ljust(12):
        token = token * 40 + GTID_DIGITS.index(ch)
    return token


def start_record(level):
    path = level / "stg_0001" / "StUnit01.bin"
    data = bytearray(path.read_bytes())
    version, region = struct.unpack_from("<II", data)
    if version != 3 or region < 12 or region + 0x50 > len(data):
        raise ValueError(f"unsupported first-unit header in {path}")
    return path, data, region + 0x30


def describe(level):
    _, data, start = start_record(level)
    x, y, z, heading, primary, secondary = struct.unpack_from("<4f2Q", data, start)
    return {"position": [x, y, z], "heading": heading, "primary": weapon_name(primary),
            "secondary": weapon_name(secondary) or None, "available_weapons": available_weapons(level)}


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 3.4e38:
        raise ValueError("expected a finite float32 coordinate or heading")
    return value


def edit_start(level, changes):
    fields(changes, ("position", "heading", "primary", "secondary"))
    path, data, start = start_record(level)
    if "position" in changes:
        position = changes["position"]
        if not isinstance(position, list) or len(position) != 3:
            raise ValueError("position needs three numbers in Xbox world coordinates")
        struct.pack_into("<3f", data, start, *(number(v) for v in position))
    if "heading" in changes:
        struct.pack_into("<f", data, start + 12, number(changes["heading"]) % 360)
    available = available_weapons(level)
    for key, offset in (("primary", 16), ("secondary", 24)):
        if key in changes:
            name = changes[key]
            token = 0 if key == "secondary" and name is None else weapon_id(name, available)
            struct.pack_into("<Q", data, start + offset, token)
    path.write_bytes(data)


def copy_assets(source, target):
    """Keep staged assets editable even when the disc extraction is read-only."""
    if source.is_dir():
        target.mkdir(parents=True, exist_ok=True)
        for entry in source.iterdir():
            copy_assets(entry, target / entry.name)
    else:
        shutil.copyfile(source, target)
    shutil.copystat(source, target)
    mode = target.stat().st_mode
    if not mode & stat.S_IWUSR:
        target.chmod(mode | stat.S_IWUSR)


def build(game, package, output):
    recipe = fields(json.loads((package / "mission.json").read_text(encoding="utf-8-sig")), ("missions", "red_hit_effects"))
    red = recipe.get("red_hit_effects", False)
    if type(red) is not bool:
        raise ValueError("red_hit_effects must be true or false")
    missions = recipe.get("missions", {})
    if not isinstance(missions, dict) or (not missions and not red) or set(missions) - set(SLOTS):
        raise ValueError("missions must map campaign slots (such as level_00) to edits")
    if not (game / "default.xbe").is_file() or not (game / "GlobData.bin").is_file():
        raise ValueError("game must be the extracted retail game directory")
    if output.exists() or output.is_relative_to(game) or output.is_relative_to(package):
        raise ValueError("output must be a new path outside the input game and mission package")
    assets = package / "levels"
    if assets.exists() and any(p.name not in missions or not p.is_dir() for p in assets.iterdir()):
        raise ValueError("each replacement folder in levels must name a slot in missions")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".black-mission-") as temp:
        staged = Path(temp) / "game"
        copy_assets(game, staged)
        for slot, edits in missions.items():
            fields(edits, ("start",))
            level = staged / "levels" / slot
            replacements = assets / slot
            if replacements.is_dir():
                copy_assets(replacements, level)
            if "start" in edits:
                edit_start(level, edits["start"])
        if red:
            for slot in SLOTS:
                red_hit_effects(staged / "levels" / slot / "LevelDat.bin")
        if output.exists():
            raise ValueError(f"destination already exists: {output}")
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="read the native start record for one mission")
    inspect.add_argument("game", type=Path)
    inspect.add_argument("slot", choices=SLOTS)
    compile_cmd = commands.add_parser("build", help="build a separate playable game directory")
    for name in ("game", "package", "output"):
        compile_cmd.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            print(json.dumps(describe(args.game / "levels" / args.slot), indent=2))
        else:
            build(args.game.resolve(), args.package.resolve(), args.output.resolve())
            print(f"Built mission data at {args.output}")
    except (OSError, ValueError, OverflowError, struct.error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
