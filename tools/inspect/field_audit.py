"""Compare serialized MonoBehaviour field names in the mod bundle with the game's current IL2CPP fields.
Usage: field_audit.py MOD_BUNDLE OUT.md   (run from project root with tools/venv python -I)"""
import sys, os, UnityPy
sys.path.insert(0, 'tools')
import il2cpp108 as il
bundle, out = sys.argv[1:3]
env = UnityPy.load(bundle)
mod = {}   # class -> set(fields)
seen = {}
# one object per distinct serialized type (script) is enough; avoid reading every MonoBehaviour
for o in env.objects:
    if o.type.name != 'MonoBehaviour': continue
    try:
        st = o.serialized_type
        k = id(st)
        if k in seen: continue
        seen[k] = 1
        cn = o.read().m_Script.read().m_ClassName
        node = st.node
        if node is None: continue
        if cn in mod: continue
        mod[cn] = {c.m_Name for c in node.m_Children}
    except Exception: continue
BASE = {'m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Enabled','m_EditorHideFlags','m_Script','m_Name','m_EditorClassIdentifier','Base','data','size','array','m_FileID','m_PathID','m_Component','m_Pad'}
lines = ['# Field audit: mod bundle vs game build %s' % il.steam_build(), '']
nogame = []
for cn in sorted(mod):
    gf = il.fields_of(cn)
    if gf is None: nogame.append(cn); continue
    gset = set(gf)
    # IL2CPP backing fields look like <X>k__BackingField; ignore
    gset = {g for g in gset if '<' not in g}
    m = {x for x in mod[cn] if x not in BASE and not x.startswith('m_') or x in gset}
    missing = sorted(gset - mod[cn])      # game has, mod lacks
    extra = sorted(x for x in mod[cn] if x not in gset and x not in BASE and not x.startswith('m_'))
    if missing or extra:
        lines.append(f'## {cn}')
        if missing: lines.append('- game fields mod lacks (code defaults): ' + ', '.join(missing))
        if extra: lines.append('- mod fields game lacks (ignored/renamed): ' + ', '.join(extra))
lines += ['', '## Classes in mod with no game type (dropped or mod-only)', ', '.join(nogame)]
open(out, 'w').write('\n'.join(lines))
print(len(mod), 'classes;', len(nogame), 'without game type')
