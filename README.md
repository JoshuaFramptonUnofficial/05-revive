# 05 Revive

**Redistribution of this mod is strictly prohibited without permission from Frampton (`@framptonbtw`).** Do not re-upload, mirror, repack or host built `.wotwmod` files, bundles, or any assets from this mod. Link to the official download page instead.

Public source repo for **Project 05 Revive** (now **05 Revive: Reborn** 3.0.0), a *War of the Worlds: Red Horizon* mod bringing back the 2005 movie tripods. By [@framptonbtw](https://github.com/JoshuaFramptonUnofficial) and ZTMY. Original 2005 tripod by EldeBH and Flipswitch Games.

**Want to play it?** Download it from this repo's [Releases](https://github.com/JoshuaFramptonUnofficial/05-revive/releases) page, the project website (<https://joshuaframptonunofficial.github.io/wotw-mods/>), or Redline. Don't grab re-uploads from anywhere else.

## Closed-source 3D models
The mod now includes 3D models worked on by **Frampton and ZTMY** (along with their textures and meshes). Those models are **closed source** and are **not to be redistributed, ripped, extracted or reused at all**, with or without credit. They are not in this repo.

## What is in this repo
This repo holds the public build scripts from **Project 05 Revive 2.2.3** (the Python scripts that patch the original "2005 Tripod Restored" bundle using [UnityPy](https://github.com/K0lb3/UnityPy), verify the output, and pack a `.wotwmod`). The 3.0.0 **05 Revive: Reborn** release builds on top of private joint-mod assets and closed-source models, so those files aren't hosted here.

No game files, bundles, built mods or closed-source models are in the source tree, and none may be added (see [LICENSE](LICENSE)).

## Pull requests welcome
If you spot a bug and fix it, please open a PR that **includes the actual source code fix**, not just a bug report or a patched `.wotwmod`. Even small fixes help a lot. See [CONTRIBUTING.md](CONTRIBUTING.md) for what to include.

## What you need
- Windows, [Git Bash](https://git-scm.com/), Python 3.11+ and about 6 GB of free RAM per build.
- The game (Steam, app 5266200).
- The original **2005 Tripod Restored 1.3.1** bundle. You need your own copy. It is not included.
- Optional, for extra audio: the 2005 sound pack and rising music file (`extra-assets/`, see `tools/build/editions.json`). Without them the main edition's rising music and the OG Movie Sounds edition won't build.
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

**New to this, or to modding?** Open the repo in an AI coding agent and give it the starter prompt in [prompt.md](prompt.md). It sets up the environment and reads through the project. Still check what it writes: make sure every fix has real evidence, passes `verify_values` and `verify_diff`, and gets tested in game before you open a PR.

## Build a test mod (2.2.3 scripts)
```bash
bash tools/build/build_all.sh test-a 2.2.3        # both editions into scratch/builds/test-a/
bash tools/build/build_all.sh test-a 2.2.3 movie  # main edition only
```
Every build runs `verify_values.py` (final value of every change) and `verify_diff.py` (only the intended objects changed). Drop the `.wotwmod` into your game's Mods folder to test it, with the game closed. Only keep one edition installed at a time.

## Layout
- `tools/build/build_201.py` holds the changes: one `fix_*` function per fix, commented with what it changes and why. It edits bundle data only, not the game's own scripts.
- `tools/build/verify_values.py` checks every change. New fixes need a check line here.
- `tools/dis108.py`, `disfull.py`, `il2cpp108.py` read older game builds (before build 27459165, 17 Dec 2026). `tools/inspect/` has data readers.
- `tools/runtime-inspector/` is a Frida tool for checking things inside the running game.

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md). Find the real cause first, keep the change small, include the source code fix in your PR, add a verify line, and say how you tested it in game.

## Videos and streams
Go for it. Monetized is fine. Just credit **05 Revive: Reborn / Project 05 Revive by @framptonbtw and ZTMY** (base model: EldeBH and Flipswitch Games) and put the official download link in the description.

## Copyright and DMCA
If you own something used here and want it taken down, message **@framptonbtw** on Discord and it will be sorted quickly.

## License
[05 Revive Source License](LICENSE). Strictly no redistribution of the mod or its built files without written permission from Frampton (`@framptonbtw`). The 3D models worked on by Frampton and ZTMY are closed source and may not be redistributed at all. Reading the scripts, building for personal use, and sending PRs with source fixes are fine.
