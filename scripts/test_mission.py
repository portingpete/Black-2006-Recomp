import json
from pathlib import Path
import stat
import struct
import tempfile
import unittest

import mission


class MissionBuildTests(unittest.TestCase):
    def test_campaign_build_keeps_original_level_and_profiles_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game, package, output = root / "original", root / "mod", root / "output"
            for directory in ("chars", "data", "export", "language", "sound", "videos", "levels/global"):
                (game / directory).mkdir(parents=True)
            (game / "default.xbe").touch()
            inventory = bytearray(0x50)
            struct.pack_into("<I", inventory, 0x10, 0x20)
            struct.pack_into("<BBHI", inventory, 0x20, 2, 1, 0, 0x10)
            (game / "GlobData.bin").write_bytes(inventory)
            unit = Path("stg_0001/StUnit01.bin")
            stock = game / "levels/level_00" / unit
            stock.parent.mkdir(parents=True)
            record = bytearray(0x60)
            struct.pack_into("<II", record, 0, 3, 12)
            stock.write_bytes(record)
            profile = Path("UDATA/45410083/player/profile.bin")
            (game / profile).parent.mkdir(parents=True)
            (game / profile).write_bytes(b"retail progress")
            package.mkdir()
            point = {"objective": "Return to the gate", "position": [3, 4, 5], "radius": 2}
            recipe = {"campaign": {"title": "Courier", "start": {"heading": 45}, "waypoints": [point]}}
            manifest = package / "mission.json"
            manifest.write_text(json.dumps(recipe), encoding="utf-8")
            mission.build(game, package, output)
            mount = output / "campaigns/level_09"
            self.assertEqual(struct.unpack_from("<f", (mount / "levels/level_09" / unit).read_bytes(), 12 + 0x3C), (45,))
            self.assertEqual((output / "levels/level_00" / unit).read_bytes(), record)
            self.assertEqual((output / profile).read_bytes(), b"retail progress")
            self.assertFalse((mount / profile).exists())
            magic, count, title, objective, *coords = struct.unpack("<4sI48s96s4f", (mount / "campaign.bin").read_bytes())
            self.assertEqual((magic, count, title.rstrip(b"\0"), objective.rstrip(b"\0"), coords),
                             (b"BCM1", 1, b"Courier", b"Return to the gate", [3, 4, 5, 2]))
            point["radius"] = -1
            manifest.write_text(json.dumps(recipe), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "radius"):
                mission.build(game, package, root / "invalid")
            self.assertFalse((root / "invalid").exists())

    def test_read_only_stage_can_be_replaced_and_edited(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game, package, output = root / "game", root / "package", root / "built"
            stage = Path("levels/level_00/stg_0001/StUnit01.bin")
            original, replacement = game / stage, package / stage
            original.parent.mkdir(parents=True)
            replacement.parent.mkdir(parents=True)
            (game / "default.xbe").touch()
            inventory = bytearray(0x50)
            struct.pack_into("<I", inventory, 0x10, 0x20)
            struct.pack_into("<BBHI", inventory, 0x20, 2, 1, 0, 0x10)
            (game / "GlobData.bin").write_bytes(inventory)
            record = bytearray(0x60)
            struct.pack_into("<II", record, 0, 3, 12)
            original.write_bytes(record)
            record[-1] = 42
            replacement.write_bytes(record)
            recipe = {"missions": {"level_00": {"start": {"heading": 135}}}}
            (package / "mission.json").write_text(json.dumps(recipe), encoding="utf-8")

            read_only = (original, replacement, original.parent, replacement.parent)
            modes = [path.stat().st_mode for path in read_only]
            try:
                for path, mode in zip(read_only, modes):
                    path.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
                mission.build(game, package, output)
                self.assertEqual(original.read_bytes()[-1], 0)
                self.assertEqual(replacement.read_bytes(), record)
                self.assertTrue(all(not path.stat().st_mode & stat.S_IWUSR for path in read_only
                                    if path.is_file()))
                result = (output / stage).read_bytes()
                struct.pack_into("<f", record, 12 + 0x30 + 12, 135.0)
                self.assertEqual(result, record)
            finally:
                for path, mode in reversed(list(zip(read_only, modes))):
                    path.chmod(mode)


if __name__ == "__main__":
    unittest.main()
