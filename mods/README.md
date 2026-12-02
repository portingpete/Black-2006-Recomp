# Custom missions

## Dead Letter

Dead Letter adds campaign slot `level_09`. It uses Veblensk's street geometry for a courier mission. Collect the dispatch from the burned-out car, then deliver it farther down the street beyond the burning cars. Pause to see the current objective and distance. At extraction, choose **Finish mission** in the pause menu.

Build with Python 3.9 or newer and a copy of the BLACK starter containing this version of the port. Use a new destination outside the original extraction.

```powershell
python scripts/mission.py build game mods/dead-letter K:/BLACK-Custom/game
```

Launch that starter with the native menus enabled. The in-game campaign picker offers **Original Campaign** and **Dead Letter**. Choose a slot, press Start and select the mission and difficulty. Relaunch to choose the other slot. The add-on has a separate disc mount under `game/campaigns/level_09` for its assets and Xbox profiles, and a separate `save/level_09` directory. Allow space for the extracted game plus a copy of its shared assets and first mission.

The sample recipe defines an ordered list of spherical waypoints in Xbox world coordinates. Entering each radius advances the objective. Finishing records completion for that route in its own save directory. A new deployment starts at the first waypoint. Replace files under `levels/level_09/` in your package to supply your own compatible stage assets. Titles and objectives support printable ASCII, except the percent sign. The starter supports one bonus campaign, based on the Veblensk stage.

## Retail mission variants

A variant edits an existing campaign slot. A separate BLACK starter folder holds the playable variant and its own saves. The launcher, difficulty selection, objectives and streaming follow the normal campaign flow for that slot.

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

The builder accepts compiled native geometry, collision and stage files. Use the `campaign` recipe to give those assets the bonus slot.

## Red character hits

Build the included `mods/red-hit-effects` package the same way, or add `"red_hit_effects": true` at the top level of a mission recipe. It tints the two flash emitters belonging to character hits in each campaign mission. Dust, cloth, concrete fragments, opacity and the shared particle textures retain their original values.
