# Contributing

Pull requests are welcome, especially bug fixes that include the actual source code fix. If you've fixed something in your own build, send the script change in a PR so everyone can get it in the next release instead of just opening an issue or dropping a patched file.

## Before you start
- Read the [LICENSE](LICENSE). Redistribution of the mod is strictly prohibited without permission from Frampton (`@framptonbtw`), and the 3D models worked on by Frampton and ZTMY are closed source and must not be redistributed at all.
- By opening a PR you agree to the license terms. Only submit work you made yourself or are allowed to share.
- **No game files or closed-source assets**: never add bundles, 3D models, textures, audio, decompiled game code, built `.wotwmod` files or the original mod bundle. PRs that do will be closed.
- For big changes, open an issue first so we don't end up doing the same work twice.

## What makes a good PR
1. **Include the source code fix.** Don't just post a built file or a loose patch, put the fix in the scripts (`tools/build/build_201.py`, etc.) so it rebuilds cleanly.
2. **Find the real cause.** Check what the game's scripts or bundle data actually do before changing a value, and note what you found in the PR. (`tools/disfull.py` only reads builds before 27459165.)
3. **Keep it small.** One `fix_*` function in `tools/build/build_201.py` with a short comment saying what it changes and why. Use the shared `tree(o)` cache (calling `read_typetree()` twice on the same object wipes earlier edits).
4. **Add a check.** One line in `tools/build/verify_values.py` for the final value. `bash tools/build/build_all.sh test-x 2.2.3` needs to pass `verify_values` and `verify_diff`.
5. **Test it in game** and write down what you did, what happened, and the game build number. If you couldn't test in game, just say so.
6. Keep the mod's identity (`id`, `creatureId`) untouched so saves and multiplayer keep working.

## Style
- Match the code and comment style already there. Skip unrelated reformatting.
- Short, plain commit messages. Keep player-facing text plain and focused on what players actually notice.

## Not accepted
Anything that redistributes built mod files or closed-source 3D models, removes credit, or bypasses the game's multiplayer checks.
