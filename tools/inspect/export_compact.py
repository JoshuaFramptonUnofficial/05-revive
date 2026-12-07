"""Compact text export of the main prefab for cheap lookups. Usage: export_compact.py BUNDLE OUTDIR"""
import sys, os, json, UnityPy
env=UnityPy.load(sys.argv[1]); out=sys.argv[2]; os.makedirs(out+'/components',exist_ok=True)
SKIP={'m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_EditorHideFlags','m_EditorClassIdentifier','m_Script','m_GameObject'}
roots=[o for o in env.objects if o.type.name=='Transform' and not o.read().m_Father.path_id]
lines=[]; comps={}
def walk(t,path,ind):
    go=t.m_GameObject.read(); p=path+'/'+go.m_Name if path else go.m_Name
    cs=[]
    for c in go.m_Components:
        try: o=c.component.read() if hasattr(c,'component') else c.read()
        except Exception: continue
        tn=o.object_reader.type.name
        if tn=='Transform': continue
        if tn=='MonoBehaviour':
            try: tn=o.m_Script.read().m_ClassName
            except Exception: tn='MonoBehaviour?'
        cs.append(tn)
        try:
            tt=o.object_reader.read_typetree()
            comps.setdefault(tn,{})[f'{o.object_reader.path_id} {p}']={k:v for k,v in tt.items() if k not in SKIP}
        except Exception: pass
    lines.append('  '*ind+f'{go.m_Name} [{go.object_reader.path_id}] '+('(off) ' if not go.m_IsActive else '')+','.join(cs))
    for ch in t.m_Children: walk(ch.read(),p,ind+1)
for r in roots:
    t=r.read(); n=t.m_GameObject.read().m_Name
    if n=='2005TripodRestored' or True:
        walk(t,'',0)
open(out+'/hierarchy.txt','w',encoding='utf8').write('\n'.join(lines))
for k,v in comps.items():
    json.dump(v,open(f'{out}/components/{k}.json','w',encoding='utf8'),default=str,separators=(',',':'))
print(len(lines),'nodes',len(comps),'component types')
