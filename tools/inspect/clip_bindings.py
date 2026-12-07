"""Which AnimationClips key transforms whose path matches given prefixes (Unity path hash = crc32 of the path).
Usage: clip_bindings.py BUNDLE ROOTPREFIX path1 [path2 ...]  (paths relative to the Animator root, e.g. Armature/Root/Hips/Hips_Rotation/Hips_Arm1.L)"""
import sys, zlib, UnityPy
env = UnityPy.load(sys.argv[1]); targets = {}
for p in sys.argv[2:]: targets[zlib.crc32(p.encode()) & 0xffffffff] = p
n = 0
for o in env.objects:
    if o.type.name != 'AnimationClip': continue
    try: t = o.read_typetree()
    except Exception: continue
    n += 1
    cb = t.get('m_ClipBindingConstant', {}).get('genericBindings', [])
    hits = {targets[b['path']] for b in cb if b['path'] in targets}
    # also scan the raw clip for m_RotationCurves / m_PositionCurves / m_EulerCurves by path string
    for key in ('m_RotationCurves', 'm_EulerCurves', 'm_PositionCurves', 'm_ScaleCurves'):
        for c in t.get(key, []): 
            if c.get('path') in targets.values(): hits.add(c['path'])
    if hits: print(t['m_Name'], len(hits), sorted(hits)[:3])
print('clips scanned', n)
