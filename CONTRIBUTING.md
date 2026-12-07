# Contributing

Thanks for helping. Pull requests are welcome for bug fixes and new features.

## Before you start
- Read the [LICENSE](LICENSE). By opening a pull request you agree to its contribution terms. Don't submit anything you didn't make or aren't allowed to share.
- **Never add game files**: no bundles, textures, audio, decompiled game code, built `.wotwmod` files or the original mod bundle. PRs that do will be closed.
- Open an issue first for anything big so we don't both build the same thing.

## What a good change looks like
1. **Find the mechanism, don't guess a number.** Read what the game's scripts do with the value (`tools/disfull.py Class.Method`) or what the data holds, then change the object that matters. Say what you found in the PR.
2. **Smallest complete change.** One `fix_*` function in `tools/build/build_201.py`, with a comment saying what it changes and why. Use the shared `tree(o)` cache for object edits (reading the same object twice with `read_typetree()` throws earlier edits away).
3. **Add a check.** One line in `tools/build/verify_values.py` for the final value. `bash tools/build/build_all.sh test-x 2.2.1` has to pass `verify_values` and `verify_diff`.
4. **Test it in game** and write down what you saw: what you did, what happened, game build number. If you can't test, say so.
5. Keep the mod's identity (`id`, `creatureId`) as it is: saves and multiplayer compare it.

## Style
- Match the surrounding code and comment density. No unrelated reformatting.
- Plain, short commit messages. Keep player-facing text (readme, notes) plain: only what players notice.

## Not accepted
Anything that publishes or redistributes built mod files, removes credit, or adds ways to bypass the game's multiplayer checks.
