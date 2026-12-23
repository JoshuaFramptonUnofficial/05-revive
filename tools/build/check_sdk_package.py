"""Check a finished .wotwmod against the rules of the official Mod SDK's packer (19 Dec 2026).

The public SDK cannot rebuild the 2005 bundle (its docs: no 2005 art is included and it cannot author the game's
internal gameplay components), but its "Pack mod file" tool is what a complete native 2005 package has to satisfy.
This re-creates the checks of ModPackageFile.cs (ValidateManifest and ValidateArchive) in SDK 1.12.2, so every build
is checked against them without Unity. Read-only: it opens the archive and never extracts it.

Usage (project root):
    tools/venv/Scripts/python.exe -I tools/build/check_sdk_package.py FILE.wotwmod [-v]
Exit code 0 = passes, 1 = fails (every problem is printed). -v also prints the manifest and the entries.
After a game update that changes the Unity version: take the new value from ModExportService.ExportEditorVersion in the
new SDK's Packages folder, and change it here and in build_all.sh together.
"""
import hashlib
import json
import os
import re
import sys
import zipfile

EXPORT_EDITOR_VERSION = "6000.7.0f1"  # ModExportService.ExportEditorVersion in SDK 1.12.2 (game build 27459165 on)
LEGACY_CAP = "legacy-2005-experience.v1"
EXECUTABLE = {".dll", ".exe", ".com", ".bat", ".cmd", ".ps1", ".vbs", ".msi", ".scr", ".so", ".dylib", ".cs",
              ".asmdef", ".asmref", ".sh", ".py"}
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{2,95}$")
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$", re.I)
SHA256 = re.compile(r"^[a-f0-9]{64}$")
problems = []


def bad(msg):
    problems.append(msg)


def safe_name(name):
    """The packer's SafeName: returns a reason when the name is refused, else None."""
    if not name or len(name) > 240 or name[0] == "/" or "\\" in name or re.search(r"[:<>|?*\x00]", name) \
            or any(ord(c) < 32 for c in name) or name.lower() == ".wotwmod-cache.json":
        return "unsafe path"
    for part in name.split("/"):
        if not part or part in (".", "..") or part.endswith(".") or part.endswith(" ") or RESERVED.match(part.split(".")[0]):
            return "unsafe path part"
    if os.path.splitext(name)[1].lower() in EXECUTABLE:
        return "executable code cannot be packaged"
    return None


def sha256(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        h.update(block)
    return h.hexdigest()


def check_archive(zf):
    infos = zf.infolist()
    if len(infos) > 4096:
        bad("more than 4096 entries")
    entries, dirs, total = {}, set(), 0
    for it in infos:
        raw = it.filename
        name = raw[:-1] if raw.endswith("/") else raw
        why = safe_name(name)
        if why:
            bad("%s: %s" % (raw, why))
        attr = it.external_attr & 0xFFFFFFFF
        kind = (attr >> 16) & 0xF000
        if attr & 0x400 or kind not in (0, 0x8000, 0x4000):
            bad("%s: linked or special entry" % raw)
        low = name.lower()
        if low in entries or low in dirs:
            bad("duplicate archive path " + raw)
        if raw.endswith("/"):
            if it.file_size:
                bad("directory entry not empty " + raw)
            dirs.add(low)
            continue
        if kind == 0x4000:
            bad("a file is marked as a directory " + raw)
        if it.file_size > 4 * 1024 ** 3 or total > 16 * 1024 ** 3 - it.file_size:
            bad("the expanded package is too large")
        if it.file_size > 64 * 1024 * 1024 and (it.compress_size == 0 or it.file_size // it.compress_size > 1000):
            bad("excessive compression ratio " + raw)
        total += it.file_size
        entries[low] = it
    for name in list(entries) + list(dirs):
        for i in range(len(name) - 1, 0, -1):
            if name[i] == "/" and name[:i] in entries:
                bad("a file is also used as a directory " + name[:i])
    m = entries.get("mod.json")
    if m is None or m.filename != "mod.json" or not (0 < m.file_size <= 65536):
        bad("the file needs one root mod.json, at most 64 KB")
        return None, infos
    return json.loads(zf.read(m).decode("utf-8-sig")), infos


def check_manifest(m, entries, zf):
    fv = m.get("formatVersion") or 0
    if not (1 <= fv <= 4) or not ID.match(m.get("id") or "") or not VERSION.match(m.get("version") or ""):
        bad("identity, version or manifest format is invalid")
    if m.get("source") == "resources":
        bad("Resources test packages cannot be distributed")
    bundle, data = m.get("bundleFile") or "", m.get("dataFile") or ""
    if not bundle and not data:
        bad("the package declares no content")
    if bundle:
        if m.get("target") != "windows-x64":
            bad("the package must target windows-x64")
        if m.get("unityVersion") != EXPORT_EDITOR_VERSION:
            bad("Rebuild the package with Unity %s before packing it (the manifest says %s)" % (EXPORT_EDITOR_VERSION, m.get("unityVersion")))
    if m.get("legacy2005Experience") and (
            fv != 1 or m.get("source") != "bundle" or m.get("slot") != "tripod"
            or not (m.get("prefabAsset") or "").strip() or not (m.get("arrivalPrefabAsset") or "").strip()
            or LEGACY_CAP not in (m.get("requiredCapabilities") or [])):
        bad("Classic 2005 support requires a complete native tripod bundle, its tripod and arrival asset addresses, and "
            + LEGACY_CAP)

    def check_hash(name, want, required):
        if not required:
            return
        if not name or not SHA256.match(want or ""):
            bad("a declared file needs its SHA-256 hash (%s)" % name)
            return
        it = entries.get(name.lower())
        if it is None or it.filename != name:
            bad("missing declared file " + name)
        elif sha256(zf.open(it)) != want:
            bad("the file does not match its manifest hash: " + name)
    if bundle:
        check_hash(bundle, m.get("bundleSha256"), True)
        bit = entries.get(bundle.lower())
        if bit is not None:
            hdr = zf.open(bit).read(96)
            if hdr.startswith(b"UnityFS\x00") and len(hdr) >= 13:
                p0 = hdr.find(b"\x00", 12)
                p1 = hdr.find(b"\x00", p0 + 1) if p0 != -1 else -1
                bver = hdr[p0 + 1:p1].decode("ascii", "replace") if p1 > p0 + 1 else ""
                if bver != EXPORT_EDITOR_VERSION:
                    bad("bundle UnityFS header version is %r, expected %r (build 27615308 BundleUnityVersion1222)" % (bver, EXPORT_EDITOR_VERSION))
    if data:
        if data.lower() not in entries:
            bad("the declared data file is missing")
        check_hash(data, m.get("dataSha256"), bool(m.get("dataSha256")))


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    verbose = "-v" in sys.argv[1:]
    if len(args) != 1:
        sys.exit(__doc__)
    path = args[0]
    if os.path.getsize(path) > 8 * 1024 ** 3:
        bad("the mod file exceeds 8 GB")
    with zipfile.ZipFile(path) as zf:
        manifest, infos = check_archive(zf)
        if verbose:
            print(json.dumps(manifest, indent=1, ensure_ascii=False))
            print("entries:", [(i.filename, i.file_size) for i in infos])
        if manifest is not None:
            check_manifest(manifest, {i.filename[:-1].lower() if i.filename.endswith("/") else i.filename.lower(): i
                                      for i in infos if not i.filename.endswith("/")}, zf)
    if problems:
        print("SDK packer rules (%s): FAIL %s" % (EXPORT_EDITOR_VERSION, os.path.basename(path)))
        for p in problems:
            print(" - " + p)
        sys.exit(1)
    print("SDK packer rules (%s): PASS %s" % (EXPORT_EDITOR_VERSION, os.path.basename(path)))


if __name__ == "__main__":
    main()
