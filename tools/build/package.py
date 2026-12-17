"""Package a built bundle as a .wotwmod (zip: mod.json + README.txt + bundle).
Usage: package.py BUNDLE PUBLISHED_MOD_JSON README OUT.wotwmod [--set key=value ...] [--readme-append TEXT_FILE]
mod.json is the published one with bundleSha256 replaced; --set overrides a top-level string field (e.g. id, displayName,
description, version) for an edition. Editions (29 Nov 2026): movie = the published manifest as is; og = --set id=... --set displayName=...
The og edition also sets its own creatureId (mod.id + ':tripod'; 6 Dec 2026): ModCatalog.Validate requires creatureId to start with
"mod.id:", and build_201.py RED_OPTOUT_CREATURE_ID gives the bundle's red-lamp definition asset the same value."""
import sys, json, hashlib, zipfile
a = sys.argv[1:]
sets = {}; adds = {}; append = None; pos = []
i = 0
while i < len(a):
    if a[i] == '--set': k, v = a[i + 1].split('=', 1); sets[k] = v; i += 2
    elif a[i] == '--add-json': k, v = a[i + 1].split('=', 1); adds[k] = json.loads(v); i += 2   # manifest key the published mod.json lacks (JSON value)
    elif a[i] == '--readme-append': append = a[i + 1]; i += 2
    else: pos.append(a[i]); i += 1
bundle, pub_modjson, readme, out = pos[:4]
h = hashlib.sha256(open(bundle, 'rb').read()).hexdigest()
m = json.load(open(pub_modjson, encoding='utf8')); m['bundleSha256'] = h
for k, v in sets.items():
    assert k in m, k
    m[k] = v
m.update(adds)
rd = open(readme, 'rb').read()
if append: rd += b'\r\n' + open(append, 'rb').read()
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('mod.json', json.dumps(m, indent=4))
    z.writestr('README.txt', rd)
    z.write(bundle, m['bundleFile'])
print(h)
