# 05 Revive

Source for **Project 05 Revive**, a *War of the Worlds: Red Horizon* mod that brings back the original 2005 tripods. Mod by [@framptonbtw](https://github.com/JoshuaFramptonUnofficial). Model credit: EldeBH and Flipswitch Games.

**Want to play it?** Download the mod from this repo's [Releases](https://github.com/JoshuaFramptonUnofficial/05-revive/releases) page, or from the project website: <https://joshuaframptonunofficial.github.io/wotw-mods/>. Only download it from those two places.

This repo is for people who want to fix bugs or add features. It holds the build scripts: they take the original "2005 Tripod Restored" bundle and apply every change on top of it with [UnityPy](https://github.com/K0lb3/UnityPy), then check the result and package it as a `.wotwmod`. No game files or bundles are in the source tree itself (built mods are only attached to Releases) and none may be added (see [LICENSE](LICENSE)).

## What you need
- Windows, [Git Bash](https://git-scm.com/), Python 3.11+ and about 6 GB of free RAM per build.
- The game (Steam, app 5266200).
- The original **2005 Tripod Restored 1.3.1** bundle. You have to get it yourself. It is not included.
- Optional, for the editions that use extra audio: the 2005 sound pack and the rising music file (`extra-assets/`, see `tools/build/editions.json`). Without them the main edition's rising music and the OG Movie Sounds edition can't be built.
- Optional, for comparing against the original 2005 build: a copy of that build.

## Set up
```bash
python -m venv venv && venv/Scripts/pip install -r tools/requirements.txt
export PYTHON="$PWD/venv/Scripts/python.exe"
export WOTW_SOURCE_BUNDLE="path/to/source-bundle-1.3.1.bundle"
export WOTW_DONOR_DATA="path/to/2005 build/War of the Worlds_Data"   # the original 2005 build, read only
export WOTW_GAME_DIR="C:/Program Files (x86)/Steam/steamapps/common/The War of the Worlds Red Horizon"
```
Other optional variables used by helper scripts: `WOTW_DONOR_DIR`, `WOTW_DONOR_DLL`, `WOTW_GAME_DATA`, `WOTW_APPMANIFEST`, `WOTW_UNITY_HUB`.

**New to this, or to modding?** Open the repo in an AI coding agent and give it the starter prompt in [prompt.md](prompt.md). It will set up the environment, learn the project and write working notes for you. Treat it as a helper, not an authority: read what it produces, check that each fix comes with evidence and passes `verify_values` and `verify_diff`, and test it in game yourself before opening a PR. Don't send changes you don't understand.

## Build a test mod
```bash
bash tools/build/build_all.sh test-a 2.2.1        # both editions into scratch/builds/test-a/
bash tools/build/build_all.sh test-a 2.2.1 movie  # main edition only
```
Every build runs `verify_values.py` (the final value of every change) and `verify_diff.py` (only the intended objects may differ). Copy the `.wotwmod` into your game's Mods folder to try it, with the game closed. Only one edition may be installed at a time.

## How the code is laid out
- `tools/build/build_201.py` is the mod: one `fix_*` function per change, each commented with what it changes and why. Changes are data edits on the bundle (the game's own scripts are not modified).
- `tools/build/verify_values.py` has one check per change. A new change needs a check line.
- `tools/dis108.py`, `disfull.py`, `il2cpp108.py` read the game's compiled code so you can see what its scripts do before you change a value. `tools/inspect/` has data readers.
- `tools/runtime-inspector/` is a Frida tool for looking inside the running game (experiments only).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Short version: find the mechanism first, make the smallest change, add a verify line, and say how you tested it in game.

## Videos and streams
Make them. Monetized is fine. Just credit **Project 05 Revive by @framptonbtw** and put the official download link in the description.

## Copyright and DMCA
If you own something that is used here and want it removed, message **@framptonbtw** on Discord and it will be dealt with promptly.

## License
[05 Revive Source License](LICENSE): free to read, build for yourself and send pull requests. Videos and streams featuring the mod are encouraged, monetized ones too: just credit it and link the official download. No redistributing built mods and no selling the mod itself.
