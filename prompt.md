# Starter prompt for AI-assisted contributing

Paste everything below the line into your AI coding agent, opened in an empty folder, to get started. It clones the repo for you. You still have to review what it produces: see "Set up" in the README.

---

I want to improve **Project 05 Revive**, a *War of the Worlds: Red Horizon* mod that brings back the 2005-movie tripods, and send fixes as pull requests. The public source repo is https://github.com/JoshuaFramptonUnofficial/05-revive. Quality comes before speed.

**Step 1: Get the repo and read it**
- Set up GitHub the way a contributor should. Check whether `git` and the GitHub CLI (`gh`) are installed and whether I'm logged in; ask me before you install anything or log me in. Fork the repo to my account, clone my fork into a new folder here, and add the original repo as the `upstream` remote so I can pull in new builds. Don't push to the original repo.
- Once it's cloned, read `README.md` and `CONTRIBUTING.md` first, then `LICENSE`. The repo has no `AGENTS.md` and no other docs, so these files and the code are all you have to start from.
- The repo holds build scripts only. The mod is made by applying data edits (with UnityPy) to the original "2005 Tripod Restored 1.3.1" bundle, which is not in the repo. Check the README's "What you need" section. Then work out my setup yourself: find the game install and its build number, my OS and tools, and whether the source bundle and the 2005 build are on this machine. Set up the environment (Python venv and environment variables), and tell me what I still have to get myself.
- Don't add game files or closed-source assets to the repo: no bundles, 3D models (the models worked on by Frampton and ZTMY are closed source and not to be redistributed at all), textures, audio, decompiled game code or built `.wotwmod` files. A PR that does will be closed. Do not redistribute built mods either.
- When you fix something, send it as a PR that includes the actual source code fix (plus its verify line), not just a report or a built file.

**Step 2: Build a baseline understanding**
- Install the REA (Reverse Engineer Anything) skills and use them as fully as you can. Also use the tools in `tools/`: `tools/inspect/` for the bundle, and the Frida tool in `tools/runtime-inspector/` (experiments only, on a running game). `tools/dis108.py`, `tools/disfull.py` and `tools/il2cpp108.py` read the game's code only on game builds older than 27459165 (17 Dec 2026); on a newer build they fail, so say so instead of guessing.
- Decompile the source bundle, and the game's code where the tools can read it (see above), and use them to learn how each change in `tools/build/build_201.py` works and why it exists. Keep that output outside the repo.
- Do a test build (`bash tools/build/build_all.sh test-a <version>`) and confirm that `verify_values.py` and `verify_diff.py` pass before you change anything.
- Ask me before you install software or change my configuration.

**Step 3: Write working documentation**
Once you understand the project, write documentation so any future AI agent or person can work on and maintain it. Cover:
- the layout, and how a build is made, verified and packaged
- how to test a change, both with the scripts and in the game
- known pitfalls, for example the shared `tree(o)` cache (reading an object twice throws earlier edits away), and keeping the mod's `id` and `creatureId` unchanged
- the PR workflow below

Put it in an `AGENTS.md` and `docs/` in my own fork, in markdown only. Keep notes, scratch builds and decompiled output out of any PR unless the maintainer asks for them.

**How to work with GitHub**
- Before each piece of work, sync my fork's `main` with `upstream`, then make a new branch from it for that one issue, with a short descriptive name. Never commit to `main`, and never force-push over history that others may have used.
- Check the open issues and pull requests first so we don't duplicate someone's work. For anything big, open an issue before you write code. Record each bug as an issue with the evidence, so the PR can link to it (`Fixes #N`).
- Make small commits with plain, short messages, as `CONTRIBUTING.md` asks. Before every commit, check `git status` and `git diff` so that nothing unintended (game files, built mods, scratch output, secrets, local paths) goes in.
- Open the pull request from my fork's branch to the original repo with `gh pr create`, but show me the title and description first and only open it once I say so. Never merge, and never post comments or issues on my behalf without showing me the text first.
- After I review it, answer reviewer feedback with new commits on the same branch, and say honestly if a requested change can't be made.

**Step 4: Find, fix and prove bugs**
I'll be contributing through PRs, so:
- Make each PR fit in with new builds of the mod. Follow the build and verify process, and don't change anything that makes saves or multiplayer builds incompatible.
- Fully verify a bug before you fix it. Show me the evidence: logs, disassembly, the data values, a repro. A theory isn't enough.
- Find the mechanism, not a guessed number. Read what the game's scripts do with the value, then change the object that matters.
- Make the smallest complete change: one `fix_*` function with a comment saying what it changes and why, plus one check line in `verify_values.py`.
- Test every fix. The scripts must pass, and I'll test it in game and tell you what I saw. Don't call it fixed until we've both confirmed it, and say so when something couldn't be tested.
- Keep each PR focused on one issue. Describe the problem, the cause, the fix and how it was tested, including the game build number, and link the issue.
- If you aren't sure about something, say so instead of guessing.
