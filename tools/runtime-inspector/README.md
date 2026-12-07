# tools/runtime-inspector: look inside the running game (experiments only)

Built to find a visual bug inside the running game. A Frida agent runs inside
`War of the Worlds.exe`, calls the game's own IL2CPP exports on the main thread and writes inventories to files; a Python driver feeds it commands.

**Rules.** Experiments only: never part of the mod, which stays bundle data plus sandboxed Lua. Use it only when the user has said so for that
session (they did on 6 Dec 2026, game open, injection allowed "for experimenting"). Nothing it changes survives a game restart. Nothing here loads
the bundle, so it is safe while the game runs, but never load a bundle while the game runs. Malwarebytes may warn about the attach: tell the user
and never change a security setting.

## Setup
- `requirements.txt`: Frida 17.31. The venv used on 6 Dec is `scratch/n1-research/venv-frida` (git-ignored). Making a new one means installing
  software: ask the user first.
- Run with that venv's `Scripts/python.exe -I insp.py ...` from this folder.
- `insp.py selftest` checks the toolchain against a throwaway process (no game involved). It passed from this folder on 6 Dec 2026.

## Use
1. `insp.py serve` (background): watches `scratch/runtime-inspector/cmd/*.cmd`, one command per file, run in name order.
2. Drop a file, e.g. `echo 'run stage=full thr=50 mesh=0 classes= cameras=0' > scratch/runtime-inspector/cmd/010-run.cmd`.
3. Read `scratch/runtime-inspector/out/010-run.summary.txt` (short tables) and `...-tripods.txt` (one JSON line per renderer under a tripod-like root).
4. Check the **hit count** in every `enable` result before asking the user anything.

| Command | Does |
| --- | --- |
| `ping` | game process and the IL2CPP exports found |
| `run stage=smoke` / `run stage=full thr=50 mesh=0 classes= cameras=0` | renderer inventory (class, path, bounds, bones, mesh, material, enabled, visible); `thr` = bounds threshold for the outside-tripods table |
| `enable <regex> <0\|1> [r\|f\|v\|s]` (mode `x`: `enable <regex> <scale> x` sets a uniform localScale on the renderer's transform; restore by setting the old value) | needs an inventory first (the cache is rebuilt by `run`). Regex matches `"<class>\|<path>"`, **no spaces** (use `.`). `f` = `forceRenderingOff` (1 hides, 0 shows; the safe default for tests), `r` = `Renderer.enabled`, `v` = VisualEffect component (replays on re-enable: avoid), `s` = VisualEffect Play (1) / Stop (0) |
| `prof N` | time every `Update`/`LateUpdate` for N seconds (`profiler.js`; built and self-tested, never run in the game). Needs `update-methods.json` |
| `status`, `stop`, `quit` | state / stop the current job / leave the loop |

Real run: `enable /Head/(Earth.Cap|Lava.Layer)$ 1 f` hid the two shells (2 hits); `... 0 f` brought them back.

## Files
| File | Role |
| --- | --- |
| `agent.js` | in-process agent: boots through the `il2cpp_*` exports, inventory jobs, live experiments (`doExperiment`) |
| `insp.py` | driver: `serve`, `selftest`, `oneshot <stage>`, parses command files, writes `out/` |
| `profiler.js` | CModule timer for Update/LateUpdate methods |
| `notify.ps1` | attention popup (WinForms, `-MessageFile <utf8 text> [-Fullscreen]`) the user asked for on 6 Dec 2026 |
| `dummy.py` | stand-in process for `selftest` |
| `pe_exports.py` | lists the PE exports of a DLL (how the 243 `il2cpp_*` exports of `GameAssembly.dll` were confirmed) |
| `update-methods.json` | RVAs of 3,490 Update/LateUpdate methods **for game build 27174492 only**; git-ignored. The script that produced it was not saved: regenerate before using `prof` on another build |

## Traps (Frida 17 and IL2CPP)
- No static `Module.findExportByName`; use `ptr.writeByteArray`; CModule tables must be JS-allocated; `NativeFunction` bool arguments are integers (0/1).
- The venv `python.exe` is only a launcher; its child is the real interpreter.
- Work happens on the main thread by hooking `Time.get_deltaTime` / `get_time`, chunked at about 6 ms; a capture of about 200,000 renderers costs one hitch.
- Calling convention: instance `(this, method)`, struct return `(retbuf, this, method)`, static `(arg, method)`. `Il2CppString` length at +0x10, UTF-16 at
  +0x14; `Il2CppArray` length at +0x18, data at +0x20. `il2cpp_domain_get_assemblies(domain, size_t*)` takes two arguments.
- VFX classes are in `UnityEngine.VFXModule` (namespace `UnityEngine.VFX`). `VFXRenderer` ignores `Renderer.enabled`.
- Known gap: the VisualEffect state read-out (`HasFloat` / `GetFloat` are instance methods taking `(this, string, method)`) was written as static calls and fails with access violations.

