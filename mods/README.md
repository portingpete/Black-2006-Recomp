# Custom missions

Build a mission variant for the supported Xbox disc with Python 3.9 or newer. Each package uses an existing campaign slot. A separate BLACK starter folder holds the playable variant and its own saves. The launcher, difficulty selection, objectives and streaming follow the normal campaign flow for that slot.

From the source checkout, inspect the original mission and build the example into a second, extracted starter folder that has no `game` directory yet.

```powershell
python scripts/mission.py inspect game level_00
python scripts/mission.py build game mods/shotgun-start K:/BLACK-Shotgun/game
```

Open the launcher in the second starter and build or play normally. On a new campaign, the example starts Veblensk City Street with the shotgun and pistol. The output requires enough disk space for one copy of the extracted game. Choose a fresh output path for subsequent builds.

## Author a package

Put `mission.json` in a directory of your choice. The keys under `missions` are directory names from the retail `game/levels` tree. The following recipe changes the first mission's player start.

```json
{
  "missions": {
    "level_00": {
      "start": {
        "position": [-4.2, -0.33, 52.56],
        "heading": 285,
        "primary": "BG1_SHG",
        "secondary": "BG1_PST"
      }
    }
  }
}
```

Each start field is optional. Position uses the first unit's world coordinates, and heading uses degrees. Place the start on playable ground in that unit. Use the weapon names printed by `inspect`, which checks the global inventory and the mission's first-person assets. Set `secondary` to `null` to clear the second slot.

To supply authored native level files, place them beside the recipe under `levels/<slot>/`, using the same filenames and subdirectories as the Xbox loader. For example, `levels/level_00/stg_0001/StUnit01.bin` supplies the first unit's stage data. Declare the slot with an empty object if all edits are in files. The builder overlays the files onto the copied campaign, then applies the recipe. Share the recipe and original assets you have authored. Each player supplies their extracted game.

The builder supports compiled mission files and player starts. New campaign menu entries and compiling geometry, collision, or scripts from an editor remain open work.

## Red character hits

Build the included `mods/red-hit-effects` package the same way, or add `"red_hit_effects": true` at the top level of a mission recipe. It tints the two flash emitters belonging to character hits in each campaign mission. Dust, cloth, concrete fragments, opacity and the shared particle textures retain their original values.
