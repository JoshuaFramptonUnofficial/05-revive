# Starter prompt for AI-assisted contributing

Paste everything below the line into your AI coding agent (opened in your clone of this repo) to get started. You still have to review what it produces: see "Set up" in the README.

---

I've cloned the public source repo for **Project 05 Revive**, a *War of the Worlds: Red Horizon* mod that brings back the 2005-movie tripods: https://github.com/JoshuaFramptonUnofficial/05-revive. I want to improve it and send fixes as pull requests. Quality comes before speed.

**Step 1: Read what the repo has**
- Read `README.md` and `CONTRIBUTING.md` first, then `LICENSE`. The repo has no `AGENTS.md` and no other docs, so these files and the code are all you have to start from.
- The repo holds build scripts only. The mod is made by applying data edits (with UnityPy) to the original "2005 Tripod Restored 1.3.1" bundle, which is not in the repo. Check the README's "What you need" section. Then work out my setup yourself: find the game install and its build number, my OS and tools, and whether the source bundle and the 2005 build are on this machine. Set up the environment (Python venv and environment variables), and tell me what I still have to get myself.
- Don't add game files to the repo: no bundles, textures, audio, decompiled game code or built `.wotwmod` files. A PR that does will be closed.

**Step 2: Build a baseline understanding**
- Install the REA (Reverse Engineer Anything) skills and use them as fully as you can. Also use the tools in `tools/`: `dis108.py`, `disfull.py`, `il2cpp108.py`, `tools/inspect/` and the Frida tool in `tools/runtime-inspector/` (experiments only).
- Decompile the source bundle and the game's code, and use them to learn how each change in `tools/build/build_201.py` works and why it exists. Keep that output outside the repo.
- Do a test build (`bash tools/build/build_all.sh test-a <version>`) and confirm that `verify_values.py` and `verify_diff.py` pass before you change anything.
- Ask me before you install software or change my configuration.

**Step 3: Write working documentation**
Once you understand the project, write documentation so any future AI agent or person can work on and maintain it. Cover:
- the layout, and how a build is made, verified and packaged
- how to test a change, both with the scripts and in the game
- known pitfalls, for example the shared `tree(o)` cache (reading an object twice throws earlier edits away), and keeping the mod's `id` and `creatureId` unchanged
- the PR workflow below

Put it in an `AGENTS.md` and `docs/` in my own fork, in markdown only. Keep notes, scratch builds and decompiled output out of any PR unless the maintainer asks for them.

**Step 4: Find, fix and prove bugs**
I'll be contributing through PRs, so:
- Make each PR fit in with new builds of the mod. Follow the build and verify process, and don't change anything that makes saves or multiplayer builds incompatible.
- Fully verify a bug before you fix it. Show me the evidence: logs, disassembly, the data values, a repro. A theory isn't enough.
- Find the mechanism, not a guessed number. Read what the game's scripts do with the value, then change the object that matters.
- Make the smallest complete change: one `fix_*` function with a comment saying what it changes and why, plus one check line in `verify_values.py`.
- Test every fix. The scripts must pass, and I'll test it in game and tell you what I saw. Don't call it fixed until we've both confirmed it, and say so when something couldn't be tested.
- Keep each PR focused on one issue. Describe the problem, the cause, the fix and how it was tested, including the game build number. For anything big, open an issue first.
- If you aren't sure about something, say so instead of guessing.
