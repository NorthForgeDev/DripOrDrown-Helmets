# Building the mod from source

Players don't need any of this. It is for modders.

## What is in here
| Folder | |
|---|---|
| `server` | The server mod: makes the items, trader offers, presets and bot loadouts |
| `pieces` | `pieces.json` lists every piece and its colors. One `.py` per piece says what is cloth, webbing, padding or hardware |
| `patterns` | The camo patterns |
| `tools` | Paint the textures and build the mod |

The original models and textures are **not** in this repo. The tools take them from your own installation. The camo patterns in `patterns` were taken from the game's own gear.

## Build it yourself
You need an SPT 5.0 installation, Python 3.12 or newer and the .NET 10 SDK. Blender is only needed for preview pictures.

1. `pip install -r requirements.txt`
2. Copy `local.example.json` to `local.json` and fill in your folders. `spt` is only read. Everything that is made goes into `work`.
3. Copy `local.example.props` to `local.props` and set the same `work` folder (with a slash at the end).
4. `dotnet build server -c Release`
5. `python tools/textures.py` takes the gear out of your game and paints it. One piece: `python tools/textures.py h_6b47_cover`. All of them take hours.
6. `python tools/build_mod.py` builds the mod into `<work>/pkg`. One piece: `python tools/build_mod.py only=h_6b47_cover`

To see a piece: `python tools/sheet.py h_6b47_cover preview original multicam black`

## Good to know
- Pouches that look alike share one place in the game's texture, and so do the left and right half of many vests. For camo looks `tools/tiles.py` gives each of them a piece of camo of its own, so no print repeats side by side or is mirrored down the middle. Only the texture coordinates of the model change.
- Item IDs come from the piece and color names in `pieces.json`. Don't rename them, or players lose the gear they own.
- After a game update that changes the original gear, the mod has to be built again.
